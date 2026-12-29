"""Check the minimum structure of the runtime CycloneDX inventory."""

import json
import re
import sys
from pathlib import Path


def validate(report: object) -> int:
    if not isinstance(report, dict) or report.get("bomFormat") != "CycloneDX":
        raise ValueError("Expected CycloneDX JSON")

    version = report.get("specVersion")
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid CycloneDX specVersion")

    components = report.get("components")
    if not isinstance(components, list) or not components:
        raise ValueError("Missing or empty component inventory")
    for index, component in enumerate(components):
        if not isinstance(component, dict):
            raise ValueError(f"Invalid component at index {index}")
        for key in ("type", "name"):
            value = component.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Invalid {key} for component at index {index}")
    return len(components)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: validate_sbom.py <sbom.cdx.json>")
    try:
        report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        count = validate(report)
    except (OSError, ValueError) as error:
        sys.exit(f"SBOM validation failed: {error}")
    print(f"CycloneDX {report['specVersion']} · {count} components")
