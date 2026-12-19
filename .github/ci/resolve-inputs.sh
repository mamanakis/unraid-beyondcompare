#!/bin/bash
set -euo pipefail
python3 .github/ci/lockfile.py validate
kasm=$(python3 .github/ci/lockfile.py tag kasmvnc)
novnc=$(python3 .github/ci/lockfile.py tag novnc)
kasm_digest=$(docker buildx imagetools inspect "$kasm" --format '{{json .Manifest}}' | jq -er '.digest')
novnc_digest=$(docker buildx imagetools inspect "$novnc" --format '{{json .Manifest}}' | jq -er '.digest')
export EXPECTED_FPR
EXPECTED_FPR=$(cat .github/SCOOTER_GPG_FPR)
metadata=$(docker run --rm -i --platform linux/amd64 -e DEBIAN_FRONTEND=noninteractive -e EXPECTED_FPR ubuntu:24.04 bash -s < .github/ci/apt-metadata.sh)
[[ $metadata != *$'\n'* && $metadata == *'|'* ]] || { echo 'Invalid vendor resolver output' >&2; exit 1; }
IFS='|' read -r version checksum <<<"$metadata"
python3 .github/ci/lockfile.py "${1:?candidate or update}" -- "$version" "$checksum" "$kasm_digest" "$novnc_digest"
