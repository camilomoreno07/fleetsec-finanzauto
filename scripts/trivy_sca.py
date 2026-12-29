"""Apply FleetSec CVSS v3 limits to a Trivy uv.lock report."""

import json
import sys
from pathlib import Path

LIMITS = {"direct": 8.0, "indirect": 9.0}


def highest_score(item: dict) -> float:
    scores = []
    for source in item.get("CVSS", {}).values():
        if "V3Score" not in source:
            continue
        score = source["V3Score"]
        if type(score) not in (int, float) or not 0 <= score <= 10:
            raise ValueError("Invalid CVSS v3 score")
        scores.append(score)
    if not scores:
        raise ValueError(f"{item['VulnerabilityID']}: missing CVSS v3, review required")
    return max(scores)


def evaluate(report: dict) -> list[str]:
    results = [r for r in report["Results"] if r["Target"] == "uv.lock" and r["Type"] == "uv"]
    if len(results) != 1:
        raise ValueError("Expected one uv.lock result")
    result = results[0]
    relations = {}
    for package in result.get("Packages", []):
        relation = package.get("Relationship")
        if relation == "root":
            continue
        if relation not in LIMITS:
            raise ValueError("Unknown dependency relationship")
        key = (package["Name"], package["Version"])
        if relations.setdefault(key, relation) != relation:
            raise ValueError("Ambiguous dependency relationship")
    if not relations:
        raise ValueError("Empty dependency inventory")

    findings = result.get("Vulnerabilities", [])
    if not isinstance(findings, list):
        raise ValueError("Invalid vulnerabilities list")
    blocked = []
    for item in findings:
        key = (item["PkgName"], item["InstalledVersion"])
        relation = relations.get(key)
        if not relation:
            raise ValueError("Finding outside the dependency inventory")
        score = highest_score(item)
        if score >= LIMITS[relation]:
            blocked.append(
                f"{key[0]} {key[1]} ({relation}) {item['VulnerabilityID']} CVSS v3 {score}"
            )
    return blocked


if __name__ == "__main__":
    try:
        blocked = evaluate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        sys.exit(f"Trivy SCA: review required ({error})")
    if blocked:
        sys.exit("\n".join(blocked))
    print("Trivy SCA: dependency policy passed")
