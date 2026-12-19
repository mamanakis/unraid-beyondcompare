#!/bin/bash
# Invoked on stdin in an isolated Ubuntu resolver; stdout is only the result.
set -euo pipefail
[[ ${EXPECTED_FPR:-} =~ ^[0-9A-F]{40}$ ]]
export LC_ALL=C
apt-get -o APT::Update::Error-Mode=any update -qq >&2
apt-get install -y --no-install-recommends -qq ca-certificates gnupg wget >&2
GNUPGHOME=$(mktemp -d)
export GNUPGHOME
trap 'rm -rf -- "$GNUPGHOME"' EXIT
wget -U 'Mozilla/5.0' -qO "$GNUPGHOME/scooter.asc" 'https://www.scootersoftware.com/DEB-GPG-KEY-scootersoftware.asc'
gpg --batch --quiet --import "$GNUPGHOME/scooter.asc"
listing=$(gpg --batch --with-colons --fingerprint "$EXPECTED_FPR")
actual=$(awk -F: '$1 == "fpr" {print $10; exit}' <<<"$listing")
[[ $actual == "$EXPECTED_FPR" ]] || { echo 'Pinned vendor primary key not found.' >&2; exit 1; }
install -m 0755 -d /etc/apt/keyrings
gpg --batch --export "$EXPECTED_FPR" > /etc/apt/keyrings/scootersoftware.gpg
test -s /etc/apt/keyrings/scootersoftware.gpg
chmod 0644 /etc/apt/keyrings/scootersoftware.gpg
printf '%s\n' 'deb [arch=amd64 signed-by=/etc/apt/keyrings/scootersoftware.gpg] https://www.scootersoftware.com/debian/ bcompare5 non-free' > /etc/apt/sources.list.d/scootersoftware.list
# Limit candidate metadata to the vendor index, not another configured APT source.
source_opts=(-o Dir::Etc::sourcelist=/etc/apt/sources.list.d/scootersoftware.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0)
apt-get "${source_opts[@]}" -o APT::Update::Error-Mode=any update -qq >&2
version=$(apt-cache "${source_opts[@]}" policy bcompare | awk '/Candidate:/ && !found {print $2; found=1}')
[[ -n $version && $version != '(none)' ]]
entries=$(apt-cache "${source_opts[@]}" show "bcompare=$version")
checksum=$(awk '/^SHA256:/ && !found {print $2; found=1}' <<<"$entries")
[[ $checksum =~ ^[0-9a-f]{64}$ ]]
printf '%s|%s\n' "$version" "$checksum"
