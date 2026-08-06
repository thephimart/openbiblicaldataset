#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <StrongsHebrew> <key>" >&2
  exit 1
fi

module="$1"
key="$2"

case "${module}" in
  StrongsHebrew) ;;
  *)
    echo "Unsupported module: ${module} (StrongsHebrew only; Greek lexicon access uses source_texts/strongs-dictionary-xml/strongsgreek.xml)" >&2
    exit 1
    ;;
esac

normalized_key="${key#H}"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SWORD_PATH="${repo_root}/tools/sword_modules" \
  diatheke -b "${module}" -k "${normalized_key}"
