#!/usr/bin/env bash
# The exported history must contain the heading from docs/orgmode/history.org.
set -euo pipefail

version=${1:?usage: scripts/set-version.sh X.Y.Z}
version=${version#v}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
  echo "not a version: $version" >&2
  exit 1
}
cd "$(dirname "$0")/.."
uv run --script docs/export.py --check

grep -qE "^${version//./\\.} \([0-9]{4}-[0-9]{2}-[0-9]{2}\)$" HISTORY.rst || {
  echo "Add $version to docs/orgmode/history.org and run uv run --script docs/export.py" >&2
  exit 1
}

for file in pyproject.toml pixi.toml; do
  sed -i -E "s|^version = \"[^\"]*\"|version = \"$version\"|" "$file"
  grep -qxF "version = \"$version\"" "$file"
done
# The entry of this package in the lock file
sed -i -E "/^name = \"wailord\"$/{n;s|^version = \"[^\"]*\"|version = \"$version\"|}" uv.lock
grep -qxF "version = \"$version\"" <<<"$(grep -A1 -xF 'name = "wailord"' uv.lock)"
# What the docs show when the package is not installed
sed -i -E "s|^    release = \"[^\"]*\"|    release = \"$version\"|" docs/conf.py
grep -qxF "    release = \"$version\"" docs/conf.py
