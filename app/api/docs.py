"""Swagger UI page. Replaces the one from FastAPI, which has no CSP, framing or integrity control."""

import hashlib
from base64 import b64encode

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

# To update: change the version and recompute both hashes from the npm package.
CDN = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.36.0/"
JS_HASH = "sha384-fUpRgC19yPykTqzdrUbdAg8NTiu16NEKf9U12J+IJWCg8/1mEI8f2+PEIz60Wyd+"
CSS_HASH = "sha384-z/AtSaOHGn5MJ5auAHXUypohywlIWLBZo1jeGmhdpVIbCnFhxAH92cwdV41oyINc"

START = 'SwaggerUIBundle({url: "/openapi.json", dom_id: "#swagger-ui"})'
# The hash lets this script run without allowing any other inline script.
START_HASH = "sha256-" + b64encode(hashlib.sha256(START.encode()).digest()).decode()

PAGE = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>FleetSec API</title>
<link rel="stylesheet" href="{CDN}swagger-ui.css" integrity="{CSS_HASH}" crossorigin="anonymous">
</head>
<body>
<div id="swagger-ui"></div>
<script src="{CDN}swagger-ui-bundle.js" integrity="{JS_HASH}" crossorigin="anonymous"></script>
<script>{START}</script>
</body>
</html>
"""

HEADERS = {
    "Content-Security-Policy": "; ".join(
        (
            "default-src 'none'",
            f"script-src {CDN} '{START_HASH}'",
            f"style-src {CDN}",
            "img-src 'self' data:",
            "connect-src 'self'",
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors 'none'",
        )
    ),
    # Same rule as frame-ancestors, for old browsers.
    "X-Frame-Options": "DENY",
}


@router.get("/docs", include_in_schema=False)
def docs_page() -> HTMLResponse:
    return HTMLResponse(PAGE, headers=HEADERS)
