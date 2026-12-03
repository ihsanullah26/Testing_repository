#!/usr/bin/env bash
set -euo pipefail
lab_root="$(cd "$(dirname "$0")/.." && pwd)"
cosign_bin="${LAB_COSIGN:-cosign}"
"$cosign_bin" initialize
source_root="$HOME/.sigstore/root/tuf-repo-cdn.sigstore.dev/targets/trusted_root.json"
if [[ ! -s "$source_root" ]]; then
  echo 'TUF initialization did not produce the expected public Sigstore trust material.' >&2
  exit 1
fi
destination="${LAB_TRUSTED_ROOT:-$lab_root/trust/trusted_root.json}"
mkdir -p "$(dirname "$destination")"
temporary="$(mktemp "$(dirname "$destination")/.trust-root.XXXXXX")"
trap 'rm -f "$temporary"' EXIT
install -m 0644 "$source_root" "$temporary"
mv "$temporary" "$destination"
