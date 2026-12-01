#!/usr/bin/env bash
# Packs an example's input files into one tarball.
# Usage: scripts/make_example.sh EXAMPLE_DIR STAGING_DIR OUT.tar.gz
# EXAMPLE_DIR holds cruise.yaml and files.txt (one path per line, relative to STAGING_DIR).
set -euo pipefail
ex=$(cd "$1" && pwd); src=$(cd "$2" && pwd); out=$(realpath "$3"); name=$(basename "$ex")
tmp=$(mktemp -d); dest="$tmp/$name"; mkdir -p "$dest"
while read -r rel; do
  [ -z "$rel" ] && continue
  mkdir -p "$dest/$(dirname "$rel")"; cp "$src/$rel" "$dest/$rel"
done < "$ex/files.txt"
cp "$ex/cruise.yaml" "$dest/cruise.yaml"
( cd "$dest" && find . -type f ! -name MANIFEST.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256 )
tar -C "$tmp" -czf "$out" "$name"
echo "wrote $out ($(du -h "$out" | cut -f1))"; sha256sum "$out"
