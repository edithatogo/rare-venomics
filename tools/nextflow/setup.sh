#!/usr/bin/env bash
# Install the self-contained Nextflow distribution and its isolated Linux runtime.
set -euo pipefail
umask 077
test "$#" = 1 || { echo 'Usage: setup.sh NEW_RUNTIME_DIRECTORY' >&2; exit 2; }
test "$(uname -sm)" = "Linux x86_64"
required="uv 0.13.15"
if ! version="$(uv --version)" || [[ "$version" != "$required" && "$version" != "$required "* ]]; then
  printf 'Nextflow setup requires %s. Check the version input in nextflow-qualification.yml.\n' "$required" >&2
  exit 1
fi
here="$(cd "$(dirname "$0")" && pwd -P)"
# Refuse an existing prefix, including partially installed or linked directories.
mkdir -- "$1"
cd "$1"
mkdir jre home

fetch() {
  local url="$1" target="$2" bytes="$3" digest="$4"
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
    --retry 2 --connect-timeout 15 --max-time 180 --max-filesize "$bytes" \
    --output "$target" "$url"
  test "$(stat -c %s "$target")" = "$bytes"
  printf '%s  %s\n' "$digest" "$target" | sha256sum --check --strict
}

fetch 'https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jre_x64_linux_hotspot_21.0.13.1_2.tar.gz' \
  jre.tar.gz 52190567 18f44fab9065217f3ba61d0eef8a7b5f3c3713aa7293001b0d4ac10ede3850f0
tar --extract --gzip --file=jre.tar.gz --strip-components=1 --directory=jre
fetch 'https://github.com/nextflow-io/nextflow/releases/download/v26.10.9/nextflow-26.10.9-dist' \
  nextflow 48902250 cc24eb05d78e9b52c5f786bc679e5d786c78fc2ef27b3cececf64032c5404a1d
chmod 700 nextflow

uv venv --no-project --python 3.15.2 venv
uv pip sync --python venv/bin/python --only-binary :all: --require-hashes "$here/requirements.txt"
