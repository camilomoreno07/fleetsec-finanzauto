"""Validate the FleetSec Dockerfile and Trivy runtime image report."""

import json
import re
import sys
from pathlib import Path


def check_bases(dockerfile: str) -> None:
    stages: set[str] = set()
    found = False
    for line in dockerfile.splitlines():
        parts = line.split()
        if not parts or parts[0].lower() != "from":
            continue
        found = True
        if len(parts) not in (2, 4) or (len(parts) == 4 and parts[2].lower() != "as"):
            raise ValueError(f"Unsupported FROM syntax: {line}")
        image = parts[1]
        if image.lower() not in stages:
            tag = image.split("@")[0].split("/")[-1].partition(":")[2]
            if not re.fullmatch(r"\d+\.\d+\.\d+([-._][\w.-]+)?", tag):
                raise ValueError(f"Expected a fixed major.minor.patch tag: {image}")
        if len(parts) == 4:
            stages.add(parts[3].lower())
    if not found:
        raise ValueError("Missing FROM instruction")


def check_report(report: dict) -> None:
    results = report.get("Results")
    if report.get("ArtifactType") != "container_image" or not isinstance(results, list):
        raise ValueError("Expected a Trivy container image report")
    if not any(
        result.get("Class") == "os-pkgs"
        and isinstance(result.get("Packages"), list)
        and result["Packages"]
        for result in results
    ):
        raise ValueError("Missing runtime OS package result")
    for result in results:
        findings = result.get("Vulnerabilities", [])
        if not isinstance(findings, list):
            raise ValueError("Invalid vulnerability list")
        for item in findings:
            severity = item.get("Severity")
            if severity == "CRITICAL":
                raise ValueError("CRITICAL finding in runtime image")
            if severity not in ("UNKNOWN", "LOW", "MEDIUM", "HIGH"):
                raise ValueError("Invalid Trivy severity")


if __name__ == "__main__":
    try:
        if len(sys.argv) == 1:
            check_bases(Path("Dockerfile").read_text(encoding="utf-8"))
        elif len(sys.argv) == 2:
            check_report(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
        else:
            raise ValueError("Usage: trivy_image.py [report.json]")
    except (OSError, ValueError, TypeError, AttributeError) as error:
        sys.exit(f"Image policy failed: {error}")
