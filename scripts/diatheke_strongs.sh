#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <StrongsGreek|StrongsHebrew> <key>" >&2
  exit 1
fi

module="$1"
key="$2"

case "${module}" in
  StrongsGreek|StrongsHebrew) ;;
  *)
    echo "Unsupported module: ${module}" >&2
    exit 1
    ;;
esac

normalized_key="${key#H}"
normalized_key="${normalized_key#G}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SWORD_PATH="${repo_root}/tools/sword_modules" \
  diatheke -b "${module}" -k "${normalized_key}"
