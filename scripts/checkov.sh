#!/usr/bin/env bash
set -euo pipefail

source_dir=${1:?Expected absolute Terraform directory}
report=${2:?Expected JSON report path}
image="bridgecrew/checkov@sha256:1c5f618d66e66483f015ece1beded362239ab77ac9de6841a3c89c44b2dadfb3" # 3.4.20
policy="$(dirname "$0")/../security/policies/checkov.jq"

docker run --rm --network none --mount "type=bind,source=$source_dir,target=/iac,readonly" \
  "$image" -d /iac --framework terraform --check CKV_AWS_24,CKV_AWS_25 \
  --skip-download -o json > "$report"

if ! jq -se -f "$policy" "$report" >/dev/null; then
  echo "Incomplete Checkov report or missing SSH/RDP policy results." >&2
  exit 1
fi
jq -r '"Checkov: \(.summary.passed) checks passed (SSH and RDP)."' "$report"
