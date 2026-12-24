# /// script
# requires-python = ">=3.11"
# dependencies = ["pypandoc-binary==1.17"]
# ///
"""Export the Org manual and package documents with a pinned Pandoc."""

import argparse
import difflib
import subprocess
import sys
from pathlib import Path

import pypandoc

DOCS = Path(__file__).resolve().parent
SOURCE = DOCS / "orgmode"
PACKAGE = {"readme", "authors", "contributing", "history"}


def render(org: Path) -> str:
    output = subprocess.run(
        [
            pypandoc.get_pandoc_path(),
            "--from=org",
            "--to=rst",
            "--standalone",
            "--wrap=auto",
            "--columns=78",
            "--lua-filter",
            DOCS / "links.lua",
            org,
        ],
        check=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
    )
    return output.stdout.strip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report stale exports without writing",
    )
    args = parser.parse_args()
    changed = False
    sources = sorted(SOURCE.glob("*.org"))
    missing = (PACKAGE | {"index", "installation", "usage", "results"}) - {
        p.stem for p in sources
    }
    if missing:
        parser.error("Missing sources: " + ", ".join(sorted(missing)))
    for org in sources:
        if org.stem in PACKAGE:
            target = DOCS.parent / f"{org.stem.upper()}.rst"
        else:
            target = DOCS / f"{org.stem}.rst"
        rendered = render(org)
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current == rendered:
            continue
        changed = True
        if args.check:
            sys.stderr.writelines(
                difflib.unified_diff(
                    current.splitlines(keepends=True),
                    rendered.splitlines(keepends=True),
                    fromfile=target.name,
                    tofile=org.name,
                )
            )
        else:
            target.write_text(rendered, encoding="utf-8", newline="\n")
            print(f"{org.name} -> {target.relative_to(DOCS.parent)}")
    if args.check and changed:
        print("Regenerate with uv run --script docs/export.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
