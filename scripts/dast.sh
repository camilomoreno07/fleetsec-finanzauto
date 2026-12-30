#!/usr/bin/env bash
# Escanea con ZAP un staging efímero de la API segura. Uso: scripts/dast.sh <carpeta de salida>
set -euo pipefail

mkdir -p "${1:?Falta la carpeta de salida}"
DAST_OUT="$(cd "$1" && pwd)"
export DAST_OUT
# ZAP escribe con otro usuario dentro del contenedor.
chmod 777 "$DAST_OUT"
rm -f "$DAST_OUT"/{zap.json,zap.html,openapi.json,zap-openapi.json,api.log}

compose() {
  docker compose --env-file .env.secure -f compose.secure.yml -f security/zap/compose.yml \
    -p "fleetsec-staging-$$" "$@"
}
trap 'compose --profile dast down -v --rmi local' EXIT

compose up -d --build --wait api
compose exec -T api python -c \
  'import urllib.request as r; print(r.urlopen("http://127.0.0.1:8000/openapi.json").read().decode())' \
  > "$DAST_OUT/openapi.json"
jq 'del(.paths[][] | select(.requestBody.content["application/xml"]) | .requestBody)' \
  "$DAST_OUT/openapi.json" > "$DAST_OUT/zap-openapi.json"

# Un único login. El token dura 30 minutos, más que el escaneo, y muere con el staging.
token="$(compose exec -T api python -c '
import json, os, urllib.parse, urllib.request
form = {"email": "user15@example.com", "password": os.environ["APP_DEMO_PASSWORD"]}
data = urllib.parse.urlencode(form).encode()
url = "http://127.0.0.1:8000/api/v1/auth/login"
print(json.load(urllib.request.urlopen(url, data))["access_token"])')"
if [ "${GITHUB_ACTIONS:-}" = true ]; then echo "::add-mask::$token"; fi

status=0
ZAP_AUTH_HEADER_VALUE="Bearer $token" compose run --rm zap || status=$?
compose logs --no-log-prefix --no-color api > "$DAST_OUT/api.log"

if grep -rqF "$token" "$DAST_OUT"; then
  echo "El JWT aparece en los resultados" >&2
  exit 1
fi
exit "$status"
