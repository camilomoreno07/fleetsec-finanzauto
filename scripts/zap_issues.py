"""Open one GitHub issue per MEDIUM finding of ZAP, without repeating the ones still open."""

import json
import os
import sys
from pathlib import Path

from break_glass import BOT, api

LABEL = "security/medium"


def marker(reference: str) -> str:
    return f"<!-- fleetsec-dast:{reference} -->"


def describe(alert: dict, sha: str, run_url: str) -> str:
    # Scanned URLs are untrusted text: without backticks or new lines they stay in the block.
    places = "\n".join(
        " ".join(f"{item['method']} {item['uri']} {item['param']}".replace("`", "'").split())
        for item in alert["instances"][:10]
    )
    return (
        f"{marker(alert['alertRef'])}\nHallazgo MEDIUM de OWASP ZAP en el staging efímero.\n\n"
        f"Regla `{alert['alertRef']}` · CWE-{alert['cweid']} · {alert['count']} casos\n\n"
        f"```text\n{places}\n```\n\n"
        f"Revisión `{sha}` · [Ejecución e informe]({run_url})\n\n"
        "Corregir o documentar la decisión con razón, fecha y responsable antes de cerrar."
    )


def publish(report: dict, sha: str, run_url: str) -> list[tuple[str, int, bool]]:
    alerts = [a for site in report["site"] for a in site["alerts"] if a["riskcode"] == "2"]
    if not alerts:
        return []
    if not any(label["name"] == LABEL for label in api("labels?per_page=100", pages=True)):
        api("labels", {"name": LABEL, "color": "FBCA04"})
    opened = [
        issue
        for issue in api("issues?state=open&labels=security%2Fmedium&per_page=100", pages=True)
        if issue["user"]["login"] == BOT
    ]
    results = []
    for alert in alerts:
        reference = alert["alertRef"]
        known = [i["number"] for i in opened if marker(reference) in (i["body"] or "")]
        if known:
            results.append((reference, known[0], False))
            continue
        issue = {
            "title": f"[MEDIUM] ZAP {reference} · {alert['name']}",
            "body": describe(alert, sha, run_url),
            "labels": [LABEL],
        }
        results.append((reference, api("issues", issue)["number"], True))
    return results


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text())
    issues = publish(data, os.environ["HEAD_SHA"], os.environ["RUN_URL"])
    print(f"### Issues {LABEL}\n")
    for reference, number, created in issues:
        print(f"- ZAP {reference}: #{number} ({'creado' if created else 'ya estaba abierto'})")
    if not issues:
        print("Sin hallazgos MEDIUM.")
