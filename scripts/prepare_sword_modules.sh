#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
src_root="${repo_root}/source_texts"
dest_root="${repo_root}/tools/sword_modules"

mkdir -p "${dest_root}"

extract_module() {
  local zip_path="$1"
  if [[ ! -f "${zip_path}" ]]; then
    echo "Missing source archive: ${zip_path}" >&2
    exit 1
  fi
  if command -v unzip >/dev/null 2>&1; then
    unzip -q -o "${zip_path}" -d "${dest_root}"
  else
    python3 -m zipfile -e "${zip_path}" "${dest_root}"
  fi
}

extract_module "${src_root}/kjv1769/KJV.zip"
extract_module "${src_root}/strongshebrew/StrongsHebrew.zip"
extract_module "${src_root}/strongsgreek/StrongsGreek.zip"

if [[ ! -d "${dest_root}/mods.d" ]] || [[ ! -d "${dest_root}/modules" ]]; then
  echo "SWORD workspace is missing mods.d or modules after extraction." >&2
  exit 1
fi

echo "SWORD workspace prepared at: ${dest_root}"
echo "Try: SWORD_PATH=${dest_root} diatheke -b system -k modulelist"
