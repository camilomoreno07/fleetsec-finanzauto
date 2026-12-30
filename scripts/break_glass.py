"""Validate an emergency request. Only the trusted main workflow can notify."""

import base64
import json
import os
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

DIRECTORY = "security/break-glass/"
FIELDS = {"reason", "owner", "scope", "rollback", "created_at", "expires_at"}
BOT = "github-actions[bot]"


def api(route: str, body: dict | None = None, *, pages: bool = False) -> dict | list:
    command = ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{route}"]
    if pages:
        command.extend(["--paginate", "--slurp"])
    if body is not None:
        command.extend(["--method", "POST", "--input", "-"])
    result = subprocess.run(
        command,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        timeout=60,
        input=json.dumps(body) if body is not None else None,
    )
    data = json.loads(result.stdout)
    return [row for page in data for row in page] if pages else data


def read_file(route: str) -> str:
    encoded = api(route)["content"]
    if len(encoded) > 16384:
        raise ValueError("File exceeds the emergency policy size limit")
    return base64.b64decode(encoded).decode()


def owners_at(base: str, author: str) -> set[str]:
    text = read_file(f"contents/.github/CODEOWNERS?ref={base}")
    matches = [line.split()[1:] for line in text.splitlines() if line.startswith(f"/{DIRECTORY} ")]
    if len(matches) != 1 or any(not re.fullmatch(r"@[A-Za-z0-9-]+", x) for x in matches[0]):
        raise ValueError("Expected one explicit CODEOWNERS entry for emergency records")
    owners = {name[1:].lower() for name in matches[0]}
    if len(owners) != 2 or author in owners:
        raise ValueError("Two independent code owners other than the author are required")
    return owners


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate emergency record key")
    return fields


def validate_record(text: str, author: str, now: datetime) -> None:
    data = json.loads(text, object_pairs_hook=unique_fields)
    if (
        not isinstance(data, dict)
        or data.keys() != FIELDS
        or any(not isinstance(v, str) or not v.strip() or len(v) > 500 for v in data.values())
    ):
        raise ValueError("Invalid or incomplete emergency record")
    if data["owner"].lower() != author:
        raise ValueError("The PR author must own the intervention")
    start, end = [
        datetime.strptime(data[key], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        for key in ("created_at", "expires_at")
    ]
    if not start <= now < end or end - start > timedelta(hours=24):
        raise ValueError("Expected an active UTC window of at most 24 hours")


def critical_issue(number: int, sha: str, path: str, notify: bool) -> int:
    title = f"[CRITICAL] Break-glass PR #{number} · {sha}"
    marker = f"<!-- fleetsec-emergency:{number}:{sha} -->"
    issues = api("issues?state=all&labels=CRITICAL&per_page=100", pages=True)
    for issue in issues:
        if (
            "pull_request" not in issue
            and issue["user"]["login"] == BOT
            and issue["title"] == title
            and marker in (issue["body"] or "")
            and any(label["name"] == "CRITICAL" for label in issue["labels"])
        ):
            if issue["state"] != "open":
                raise ValueError("Critical issue closed. Review the intervention before reopening.")
            return issue["number"]
    if not notify:
        raise ValueError("Missing open CRITICAL issue from GitHub Actions for this revision")
    if not any(label["name"] == "CRITICAL" for label in api("labels", pages=True)):
        api("labels", {"name": "CRITICAL", "color": "B60205"})
    # Never interpolate free-form request data in a privileged GitHub context.
    body = (
        f"{marker}\nSolicitud de emergencia del PR #{number}.\n\n"
        f"Revisión `{sha}` · Registro `{path}`.\n\n"
        "Confirmar dos aprobaciones vigentes y Security Gate. "
        "Documentar resultado, seguimiento y reversión antes del cierre."
    )
    return api("issues", {"title": title, "body": body, "labels": ["CRITICAL"]})["number"]


def run(event_pr: dict, repository: str, now: datetime, notify: bool) -> None:
    number = int(event_pr["number"])
    route = f"pulls/{number}"
    pr = api(route)
    sha = pr["head"]["sha"]
    if pr["state"] != "open" or pr["base"]["ref"] != "main" or sha != event_pr["head"]["sha"]:
        raise ValueError("PR is closed, outdated or targets a different branch")
    files = api(f"{route}/files", pages=True)
    if len(files) != pr["changed_files"]:
        raise ValueError("Incomplete PR file list")
    records = [
        item
        for item in files
        if any(item.get(key, "").startswith(DIRECTORY) for key in ("filename", "previous_filename"))
    ]
    if not records:
        print("No emergency request.")
        return
    if pr["head"]["repo"]["full_name"] != repository or pr["draft"]:
        raise ValueError("Emergency requests require a ready, same-repository PR")
    if len(records) != 1 or records[0]["status"] != "added":
        raise ValueError("Only one new record is permitted. History is append-only.")
    protected = (
        ".github/workflows/",
        ".github/CODEOWNERS",
        "scripts/break_glass.py",
        "scripts/test_break_glass.py",
    )
    if any(
        item.get(key, "").startswith(protected)
        for item in files
        for key in ("filename", "previous_filename")
    ):
        raise ValueError("Review policy changes separately from emergency requests")
    path = records[0]["filename"]
    if not re.fullmatch(DIRECTORY + r"BG-[0-9]{8}-[0-9]{2,6}\.json", path):
        raise ValueError("Expected BG-YYYYMMDD-NN.json")
    author = pr["user"]["login"].lower()
    owners = owners_at(pr["base"]["sha"], author)
    validate_record(read_file("git/blobs/" + records[0]["sha"]), author, now)
    issue = critical_issue(number, sha, path, notify)
    print(f"CRITICAL issue #{issue} · PR #{number} · {sha}")
    if notify:
        return
    decisions = {}
    for review in api(f"{route}/reviews", pages=True):
        user = review["user"]
        if user and user["type"] == "User" and review["state"] not in ("COMMENTED", "PENDING"):
            decisions[user["login"].lower()] = (review["state"], review["commit_id"])
    if any(decisions.get(owner) != ("APPROVED", sha) for owner in owners):
        raise ValueError("Both CODEOWNERS must approve this revision")
    if api(route)["head"]["sha"] != sha:
        raise ValueError("The revision changed during verification")
    print("Approved by " + ", ".join(sorted(owners)))


if __name__ == "__main__":
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    notify = os.environ["GITHUB_EVENT_NAME"] == "pull_request_target"
    run(event["pull_request"], os.environ["GITHUB_REPOSITORY"], datetime.now(UTC), notify)
