"""The generator writes the inputs that ORCA read in the trees of these tests."""

import re
import shutil
from pathlib import Path

import pytest
import yaml

import wailord.io as waio

ORCA_TESTS = Path(__file__).parent.parent
TREES = sorted(
    conf.parent
    for kind in ("test_spin", "test_surface")
    for conf in (ORCA_TESTS / kind).glob("*/orca.yml")
)


def _echo(output):
    """The input as ORCA repeats it at the top of ``output``"""
    lines = re.findall(r"(?m)^\|[ \t]*\d+> (.*)$", output.read_text())
    # A last line without a newline gets one more star
    lines[-1] = re.sub(r"\*? +\*{4}END OF INPUT\*{4}$", "", lines[-1])
    return "\n".join(lines)


def _generate(tree, where, monkeypatch, **changes):
    for path in tree.glob("*.xyz"):
        shutil.copy(path, where)
    conf = yaml.safe_load((tree / "orca.yml").read_text())
    (where / "orca.yml").write_text(yaml.safe_dump(conf | changes))
    (where / "basejob.sh").write_text("#!/bin/bash\n")
    monkeypatch.chdir(where)
    waio.inp.inpGenerator(where / "orca.yml").parse_yml()
    return {
        path.parent.relative_to(where): path.read_text()
        for path in where.rglob("orca.inp")
    }


@pytest.mark.parametrize("tree", TREES, ids=lambda tree: tree.name)
def test_inputs_are_the_ones_orca_read(tree, tmp_path, monkeypatch):
    read = {
        path.parent.relative_to(tree): _echo(path) for path in tree.rglob("orca.out")
    }
    assert _generate(tree, tmp_path, monkeypatch) == read


def test_two_states_cannot_share_a_folder(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="spin_112"):
        _generate(
            ORCA_TESTS / "test_spin" / "water",
            tmp_path,
            monkeypatch,
            spin=["1 12", "11 2"],
        )
