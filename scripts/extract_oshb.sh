#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
zip_path="${repo_root}/source_texts/oshb/OSHB-v.2.2.zip"
dest_root="${repo_root}/source_texts/oshb/xml-extracted"

if [[ ! -f "${zip_path}" ]]; then
  echo "Missing source archive: ${zip_path}" >&2
  exit 1
fi

rm -rf "${dest_root}"
mkdir -p "${dest_root}"

if command -v unzip >/dev/null 2>&1; then
  unzip -q -j -o "${zip_path}" -d "${dest_root}" "OSHB-v.2.2/*.xml"
else
  python3 -m zipfile -e "${zip_path}" "${dest_root}"
  mv "${dest_root}"/OSHB-v.2.2/*.xml "${dest_root}/"
  rm -rf "${dest_root}/OSHB-v.2.2" "${dest_root}/__MACOSX"
fi

count="$(find "${dest_root}" -maxdepth 1 -name '*.xml' | wc -l)"
echo "OSHB XML extracted to: ${dest_root} (${count} book files)"
