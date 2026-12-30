import base64
import json
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import break_glass as bg

NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)
HEAD = "a" * 40
PATH = "security/break-glass/BG-20261230-01.json"
OWNERS = Path(".github/CODEOWNERS").read_text()
DATA = {
    "reason": "Restore interrupted fleet reporting",
    "owner": "camilomoreno07",
    "scope": "Restore the previous API release",
    "rollback": "Reinstate the last stable version",
    "created_at": "2026-12-30T11:00:00Z",
    "expires_at": "2026-12-30T18:00:00Z",
}


def review(login: str, state: str = "APPROVED", sha: str = HEAD) -> dict:
    return {"user": {"login": login, "type": "User"}, "state": state, "commit_id": sha}


class EmergencyTests(unittest.TestCase):
    def setUp(self) -> None:
        silence = patch("builtins.print")
        silence.start()
        self.addCleanup(silence.stop)
        self.files = [{"filename": PATH, "status": "added", "sha": "b" * 40}]
        self.pr = {
            "number": 12,
            "state": "open",
            "draft": False,
            "user": {"login": DATA["owner"]},
            "changed_files": 1,
            "head": {"sha": HEAD, "repo": {"full_name": "org/repo"}},
            "base": {"ref": "main", "sha": "c" * 40},
        }
        self.reviews = [review("franzferro"), review("camorenopi")]
        self.issues = []
        self.labels = []
        self.record = json.dumps(DATA)
        self.calls = []

    def api(self, route: str, body: dict | None = None, **kwargs: object) -> object:
        self.calls.append((route, body))
        if route == "pulls/12":
            return self.pr
        if route == "pulls/12/files":
            return self.files
        if route.startswith(("git/blobs/", "contents/")):
            data = self.record if route.startswith("git/") else OWNERS
            return {"content": base64.b64encode(data.encode()).decode()}
        if route == "pulls/12/reviews":
            return self.reviews
        if route == "issues" and body:
            issue = {
                **body,
                "number": 1,
                "user": {"login": "github-actions[bot]"},
                "labels": [{"name": "CRITICAL"}],
                "state": "open",
            }
            self.issues.append(issue)
            return issue
        if route.startswith("issues?"):
            return self.issues
        if route == "labels":
            if body:
                self.labels.append(body)
                return body
            return self.labels
        raise AssertionError(route)

    def check(self, notify: bool = False) -> None:
        with patch.object(bg, "api", self.api):
            bg.run(self.pr, "org/repo", NOW, notify)

    def test_ordinary_pull_request(self) -> None:
        self.files[0]["filename"] = "app/main.py"
        self.check(True)
        self.check()
        self.assertFalse(self.issues)

    def test_notify_once_then_read_only_approval(self) -> None:
        self.check(True)
        self.check(True)
        self.assertEqual(len(self.issues), 1)
        self.assertEqual([x["name"] for x in self.labels], ["CRITICAL"])
        self.assertIn(HEAD, self.issues[0]["body"])
        self.calls.clear()
        self.check()
        self.assertTrue(all(body is None for _, body in self.calls))

    def test_missing_issue(self) -> None:
        with self.assertRaises(ValueError):
            self.check()

    def test_closed_or_forged_issue(self) -> None:
        self.check(True)
        for change in [
            {"state": "closed"},
            {"user": {"login": "someone"}},
            {"labels": []},
            {"body": ""},
        ]:
            with patch.dict(self.issues[0], change), self.assertRaises(ValueError):
                self.check()

    def test_invalid_approvals(self) -> None:
        self.check(True)
        for reviews in [
            [],
            [review("FranzFerro")] * 2,
            [review("camorenopi"), review("other")],
            [review("camorenopi"), review("FranzFerro", sha="d" * 40)],
            self.reviews + [review("camorenopi", "CHANGES_REQUESTED")],
            self.reviews + [review("FranzFerro", "DISMISSED")],
        ]:
            with patch.object(self, "reviews", reviews), self.assertRaises(ValueError):
                self.check()
        self.reviews.append(review("camorenopi", "COMMENTED"))
        self.check()

    def test_author_cannot_approve(self) -> None:
        self.pr["user"]["login"] = "FranzFerro"
        self.record = json.dumps({**DATA, "owner": "FranzFerro"})
        with self.assertRaises(ValueError):
            self.check(True)

    def test_invalid_request(self) -> None:
        for change in [
            {"reason": " "},
            {"scope": ""},
            {"rollback": False},
            {"owner": "other"},
            {"expires_at": "2026-12-30T12:00:00Z"},
            {"expires_at": "2027-01-01T00:00:00Z"},
            {"created_at": "2026-12-30T13:00:00Z"},
        ]:
            self.record = json.dumps({**DATA, **change})
            with self.assertRaises(ValueError):
                self.check(True)
        self.assertFalse(self.issues)

    def test_audit_log_is_append_only(self) -> None:
        for status in ["removed", "modified", "renamed"]:
            with patch.dict(self.files[0], status=status), self.assertRaises(ValueError):
                self.check(True)
        with (
            patch.dict(self.files[0], filename="other", previous_filename=PATH),
            self.assertRaises(ValueError),
        ):
            self.check(True)

    def test_multiple_or_incomplete_files(self) -> None:
        self.pr["changed_files"] = 2
        with self.assertRaises(ValueError):
            self.check(True)
        self.files.append(self.files[0])
        with self.assertRaises(ValueError):
            self.check(True)

    def test_new_commit_invalidates_both_issue_and_reviews(self) -> None:
        self.check(True)
        self.pr["head"]["sha"] = "e" * 40
        with self.assertRaises(ValueError):
            self.check()
        self.check(True)
        self.assertEqual(len(self.issues), 2)
        with self.assertRaises(ValueError):
            self.check()

    def test_policy_changes_require_a_separate_pr(self) -> None:
        self.files.append({"filename": ".github/CODEOWNERS", "status": "modified"})
        self.pr["changed_files"] = 2
        with self.assertRaises(ValueError):
            self.check(True)

    def test_repeated_json_key(self) -> None:
        self.record = self.record[:-1] + ', "reason":"New reason"}'
        with self.assertRaises(ValueError):
            self.check(True)

    def test_draft_and_fork(self) -> None:
        with patch.dict(self.pr, draft=True), self.assertRaises(ValueError):
            self.check(True)
        with (
            patch.dict(self.pr["head"]["repo"], full_name="other/repo"),
            self.assertRaises(ValueError),
        ):
            self.check(True)

    def test_invalid_owner_list(self) -> None:
        with (
            patch.object(bg, "read_file", return_value="/security/break-glass/ @Jane @jane"),
            self.assertRaises(ValueError),
        ):
            self.check(True)

    def test_stale_head(self) -> None:
        with patch.object(bg, "api", self.api), self.assertRaises(ValueError):
            bg.run({**self.pr, "head": {"sha": "f" * 40}}, "org/repo", NOW, False)


if __name__ == "__main__":
    unittest.main()
