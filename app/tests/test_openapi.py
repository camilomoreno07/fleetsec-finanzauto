from pathlib import Path

import yaml

from app.main import create_app

CONTRACT = Path(__file__).resolve().parents[1] / "openapi.yaml"


def test_openapi_contract_matches_api() -> None:
    assert CONTRACT.is_file(), "Missing app/openapi.yaml. Run make openapi."
    published = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    assert published == create_app().openapi(), (
        "API contract changed. Run make openapi and review the diff."
    )
