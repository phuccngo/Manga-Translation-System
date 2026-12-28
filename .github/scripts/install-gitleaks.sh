#!/bin/sh
# Install a pinned gitleaks release on a Linux x64 GitHub runner and verify its SHA-256.
# Used by .github/workflows/ci.yml (hook tests need it) and security.yml (secret scan).
# Update both values together from the release's gitleaks_<version>_checksums.txt.
set -eu

GITLEAKS_VERSION=8.30.1
GITLEAKS_SHA256=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb

archive="gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
dest="${RUNNER_TEMP:?RUNNER_TEMP is not set (GitHub Actions only)}/gitleaks"
mkdir -p "$dest"
curl --fail --silent --show-error --location --retry 3 \
    --output "$dest/$archive" \
    "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/${archive}"
echo "${GITLEAKS_SHA256}  $dest/$archive" | sha256sum --check --strict
tar -xzf "$dest/$archive" -C "$dest" gitleaks
echo "$dest" >>"$GITHUB_PATH"
"$dest/gitleaks" version
