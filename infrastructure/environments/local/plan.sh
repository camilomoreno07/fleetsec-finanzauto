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
run_local() {
  env -i PATH="$PATH" HOME="$work" CHECKPOINT_DISABLE=1 \
    TF_DATA_DIR="$work/terraform" TF_INPUT=0 \
    AWS_ENDPOINT_URL=https://127.0.0.1:9297 \
    AWS_SHARED_CREDENTIALS_FILE="$files/emulator_credentials" \
    AWS_CA_BUNDLE="$files/ca.pem" AWS_EC2_METADATA_DISABLED=true \
    "$@"
}

# Terraform reads both values from the current platform and the lock file.
metadata=$(run_local terraform version -json)
platform=$(awk -F'"' '$2 == "platform" {print $4}' <<< "$metadata")
version=$(awk -F'"' '$2 == "registry.terraform.io/hashicorp/aws" {print $4}' <<< "$metadata")
if [[ -z "$platform" || -z "$version" ]]; then
  echo "Missing Terraform platform or locked AWS provider version." >&2
  exit 1
fi

cache="$PWD/.terraform/provider-cache"
package="registry.terraform.io/hashicorp/aws/$version/$platform"
init=(terraform init -lockfile=readonly -no-color)
mirror=""
for directory in "$PWD/../../.terraform/providers" "$cache"; do
  if compgen -G "$directory/$package/terraform-provider-aws_v${version}_*" >/dev/null; then
    mirror=$directory
    break
  fi
done

if [[ -n "$mirror" ]]; then
  echo "Using local AWS provider $version ($platform)"
  run_local "${init[@]}" -plugin-dir="$mirror"
else
  mkdir -p "$cache"
  run_local TF_PLUGIN_CACHE_DIR="$cache" "${init[@]}"
fi
run_local terraform validate -no-color
run_local terraform plan -no-color
