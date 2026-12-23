"""Verify release version consistency and SHA-pinned GitHub Actions workflows."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")
SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")


def test_pyproject_and_pixi_versions_match() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pixi = tomllib.loads((ROOT / "pixi.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == pixi["project"]["version"]


def test_workflows_pin_actions_to_full_shas() -> None:
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    assert workflows
    unpinned: list[str] = []
    for wf in workflows:
        for lineno, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), 1):
            match = USES_RE.match(line)
            if not match:
                continue
            ref = match.group(1)
            if ref.startswith("./"):
                continue
            if not SHA_RE.match(ref):
                unpinned.append(f"{wf.name}:{lineno}: {ref}")
    assert not unpinned, f"Unpinned GitHub Actions refs: {unpinned}"


def test_release_checks_the_lock_file_in_the_sync_not_in_the_build() -> None:
    """``uv build`` has no ``--locked`` and ends with an error when it gets one."""
    path = ROOT / ".github" / "workflows" / "release.yml"
    release = path.read_text(encoding="utf-8")
    assert re.findall(r"uv build.*", release) == ["uv build"]
    assert "uv sync --locked" in release


def test_docs_seo_assets_exist() -> None:
    robots = (ROOT / "docs" / "robots.txt").read_text(encoding="utf-8")
    assert "Content-Signal: search=yes, ai-input=yes, ai-train=yes" in robots
    assert "Sitemap: https://wailord.xyz/sitemap.xml" in robots
    assert (ROOT / "docs" / "llms.txt").is_file()
    assert (ROOT / "docs" / "llms-full.txt").is_file()
