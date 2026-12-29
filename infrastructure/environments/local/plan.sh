#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# Keep credentials, TLS material and Terraform's working data out of the repo.
work=$(mktemp -d)
container=""
cleanup() {
  if [[ -n "$container" ]]; then
    docker stop -t 5 "$container" >/dev/null || true
  fi
  rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

mkdir "$work/emulator"
container=$(docker run --rm -d --pull never --memory=2g --memory-swap=2g \
  --user "$(id -u):$(id -g)" -e HOME=/home/emulator \
  -p 127.0.0.1:9297:9297 \
  -v "$work/emulator:/home/emulator/.aws/emulator" \
  aws-emulator:latest -p 9297)

files="$work/emulator/9297"
for attempt in {1..30}; do
  if [[ -s "$files/emulator_credentials" && -s "$files/ca.pem" ]]; then
    break
  fi
  sleep 1
done
if [[ ! -s "$files/emulator_credentials" || ! -s "$files/ca.pem" ]]; then
  echo "AWS Emulator did not initialize within 30 seconds." >&2
  exit 1
fi

# Do not inherit AWS profiles, endpoints or Terraform CLI options from the host.
local_terraform() {
  env -i PATH="$PATH" HOME="$work" CHECKPOINT_DISABLE=1 \
    TF_DATA_DIR="$work/terraform" TF_INPUT=0 \
    AWS_ENDPOINT_URL=https://127.0.0.1:9297 \
    AWS_SHARED_CREDENTIALS_FILE="$files/emulator_credentials" \
    AWS_CA_BUNDLE="$files/ca.pem" AWS_EC2_METADATA_DISABLED=true \
    terraform "$@"
}

local_terraform init -lockfile=readonly -no-color
local_terraform validate -no-color
local_terraform plan -no-color
