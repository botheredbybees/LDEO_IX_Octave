#!/usr/bin/env bash
# Packs an example's input files into one tarball. The same inputs give the same tarball
# (sorted names, fixed mtime and owner, no gzip timestamp), so its SHA-256 can be published.
# Usage: scripts/make_example.sh EXAMPLE_DIR STAGING_DIR OUT.tar.gz
# EXAMPLE_DIR holds cruise.yaml and files.txt (one path per line, relative to STAGING_DIR).
# Needs GNU tar (--sort, --mtime, --owner).
set -euo pipefail
ex=$(cd "$1" && pwd); src=$(cd "$2" && pwd); out=$(realpath "$3"); name=$(basename "$ex")
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
dest="$tmp/$name"; mkdir -p "$dest"
while read -r rel; do
  [ -z "$rel" ] && continue
  mkdir -p "$dest/$(dirname "$rel")"; cp -p "$src/$rel" "$dest/$rel"
done < "$ex/files.txt"
cp -p "$ex/cruise.yaml" "$dest/cruise.yaml"
( cd "$dest" && find . -type f ! -name MANIFEST.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFEST.sha256 )
chmod -R u=rwX,go=rX "$dest"      # modes must not depend on the umask
find "$dest" -exec touch -d @0 {} +
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -cf - -C "$tmp" "$name" | gzip -n > "$out"
if command -v sha256sum >/dev/null 2>&1; then sum=(sha256sum); else sum=(shasum -a 256); fi
echo "wrote $out ($(du -h "$out" | cut -f1))"; "${sum[@]}" "$out"
