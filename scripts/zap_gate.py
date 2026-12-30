"""Apply the DAST policy: OpenAPI coverage of at least 80 % and no HIGH findings."""

import hashlib
import json
import sys
from collections.abc import Iterable
from pathlib import Path

MINIMUM = 80
METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
# ZAP has no CRITICAL level: High is its maximum.
RISKS = {"3": "HIGH", "2": "MEDIUM", "1": "LOW", "0": "INFO"}


def coverage(spec: dict, log: Iterable[str]) -> dict:
    """An operation counts when the API itself logged a successful request coming from ZAP."""
    reached = set()
    for line in log:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        # The login and the health check run inside the API container, not in ZAP.
        if (
            entry.get("event") == "http_request"
            and entry["client_ip"] != "127.0.0.1"
            and 200 <= entry["status"] < 300
        ):
            reached.add((entry["method"], entry["route"], entry["user_id"] is not None))

    operations = []
    for path, item in spec["paths"].items():
        for method in METHODS & item.keys():
            bearer = any("HTTPBearer" in rule for rule in item[method].get("security", []))
            name = method.upper()
            covered = (name, path, True) in reached or (
                not bearer and (name, path, False) in reached
            )
            operations.append(
                {"method": name, "path": path, "jwt_required": bearer, "covered": covered}
            )
    if not operations:
        raise ValueError("The OpenAPI contract has no operations")
    operations.sort(key=lambda operation: (operation["path"], operation["method"]))
    covered = sum(operation["covered"] for operation in operations)
    return {
        "contract_version": spec["info"].get("version"),
        "covered": covered,
        "total": len(operations),
        "percent": round(covered * 100 / len(operations), 1),
        "passed": covered * 100 >= MINIMUM * len(operations),
        "operations": operations,
    }


def severities(report: dict) -> dict[str, int]:
    sites = [site for site in report.get("site", []) if site["@host"] == "api"]
    if len(sites) != 1:
        raise ValueError("The ZAP report does not describe the staging API")
    counts = dict.fromkeys(RISKS.values(), 0)
    for alert in sites[0]["alerts"]:
        counts[RISKS[alert["riskcode"]]] += 1
    return counts


def main(folder: Path) -> int:
    contract = (folder / "openapi.json").read_bytes()
    with open(folder / "api.log", encoding="utf-8") as log:
        result = coverage(json.loads(contract), log)
    result["contract_sha256"] = hashlib.sha256(contract).hexdigest()
    (folder / "coverage.json").write_text(json.dumps(result, indent=2) + "\n")
    found = severities(json.loads((folder / "zap.json").read_text()))

    print("### ZAP - DAST autenticado\n")
    print(f"Cobertura OpenAPI: {result['covered']}/{result['total']} ({result['percent']} %)\n")
    print("| Operación | JWT | Cubierta |\n|---|---|---|")
    for item in result["operations"]:
        marks = ["sí" if item[key] else "no" for key in ("jwt_required", "covered")]
        print(f"| `{item['method']} {item['path']}` | {marks[0]} | {marks[1]} |")
    print("\nHallazgos: " + ", ".join(f"{level} {count}" for level, count in found.items()))

    if not result["passed"]:
        print(f"\nBloqueado: la cobertura es menor que {MINIMUM} %")
    if found["HIGH"]:
        print("\nBloqueado: hay hallazgos HIGH")
    return 0 if result["passed"] and not found["HIGH"] else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
