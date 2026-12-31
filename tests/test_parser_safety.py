"""Regression tests for parser and harness safety defects."""

import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import yaml

import wailord.exp as waex
import wailord.io as waio

_FIXTURE = Path(__file__).parent / "io" / "orca" / "inpgen" / "test_orcainpgen"
_PARTS = ("mol", "HF", "spin_01", "SP", "STO-3G")


def _out(tmp_path, text, parts=_PARTS):
    folder = tmp_path.joinpath(*parts)
    folder.mkdir(parents=True)
    path = folder / "orca.out"
    path.write_text(text)
    return path


def _minimal_config(basis):
    return {
        "qc": {
            "active": True,
            "style": ["RHF"],
            "calculations": ["SP"],
            "basis_sets": [basis],
        },
        "xyz": "inp.xyz",
        "spin": ["0 1"],
        "extra": None,
        "jobscript": "basejob.sh",
    }


def _stage_generator(tmp_path, monkeypatch, cfg, xyz):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "inp.xyz").write_text(xyz)
    (tmp_path / "basejob.sh").write_text(
        "#!/bin/bash\n#SBATCH -J ORCA_CALCULATION\necho hi\n"
    )
    (tmp_path / "exp.yml").write_text(yaml.safe_dump(cfg))
    gen = waio.inp.inpGenerator(tmp_path / "exp.yml")
    gen.prjname = "wailordFold"
    return gen


def test_basis_traversal_does_not_escape(tmp_path, monkeypatch):
    outside = tmp_path / "OUTSIDE"
    outside.mkdir()
    gen = _stage_generator(
        tmp_path,
        monkeypatch,
        _minimal_config("../../OUTSIDE/pwn"),
        "1\n\nH 0 0 0\n",
    )
    with pytest.raises(ValueError):
        gen.parse_yml()
    assert list(outside.iterdir()) == []
    harness = tmp_path / "harness.sh"
    if harness.exists():
        assert "OUTSIDE" not in harness.read_text()


def test_xyz_symbol_traversal_does_not_escape(tmp_path, monkeypatch):
    outside = tmp_path / "OUTSIDE"
    outside.mkdir()
    gen = _stage_generator(
        tmp_path,
        monkeypatch,
        _minimal_config("STO-3G"),
        "1\n\n../../OUTSIDE/evil 0 0 0\n",
    )
    with pytest.raises(ValueError):
        gen.parse_yml()
    assert list(outside.iterdir()) == []


def test_harness_quotes_reject_shell_breakout(tmp_path, monkeypatch):
    marker = tmp_path / "injected"
    basis = f'6-31G"; touch {marker}; echo "'
    gen = _stage_generator(
        tmp_path,
        monkeypatch,
        _minimal_config(basis),
        "1\n\nH 0 0 0\n",
    )
    with pytest.raises(ValueError):
        gen.parse_yml()
    assert not marker.exists()
    harness = tmp_path / "harness.sh"
    if harness.exists():
        assert "touch" not in harness.read_text()


def test_symlink_input_is_not_followed(tmp_path, monkeypatch):
    target = tmp_path / "secret.txt"
    target.write_text("SECRET")
    gen = _stage_generator(
        tmp_path,
        monkeypatch,
        _minimal_config("6-31G"),
        "1\n\nH 0 0 0\n",
    )
    dest = tmp_path / "wailordFold" / "H1_inp" / "RHF" / "spin_01" / "SP" / "6-31G"
    dest.mkdir(parents=True)
    (dest / "orca.inp").symlink_to(target)
    with pytest.raises(ValueError):
        gen.parse_yml()
    assert target.read_text() == "SECRET"


def test_write_xyz_refuses_symlink(tmp_path):
    target = tmp_path / "secret.xyz"
    target.write_text("SAFE\n")
    link = tmp_path / "link.xyz"
    link.symlink_to(target)
    with pytest.raises(ValueError):
        waio.xyz.write_xyz(
            link,
            symbols=["H"],
            coordinates=[(0.0, 0.0, 0.0)],
        )
    assert target.read_text() == "SAFE\n"


def test_cookiecutter_project_name_is_not_executed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    shutil.copy(_FIXTURE / "basic.yml", tmp_path / "basic.yml")
    shutil.copy(_FIXTURE / "inp.xyz", tmp_path / "inp.xyz")
    marker = tmp_path / "PWNED"
    cfg = {
        "project_slug": "safeslug",
        "outdir": str(tmp_path / "out"),
        "project_name": (
            f'x"; __import__("os").system("touch {marker}"); y = "'
        ),
        "desc": "d",
        "author": "a",
        "year": "2020",
        "license": "MIT",
        "orca_root": "/opt/orca",
        "orca_yml": str(tmp_path / "basic.yml"),
        "inp_xyz": str(tmp_path / "inp.xyz"),
    }
    (tmp_path / "cookie.yml").write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError):
        waex.cookies.gen_base(tmp_path / "cookie.yml")
    assert not marker.exists()


def test_orca_root_is_shell_quoted(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    shutil.copy(_FIXTURE / "basic.yml", tmp_path / "basic.yml")
    shutil.copy(_FIXTURE / "inp.xyz", tmp_path / "inp.xyz")
    marker = tmp_path / "root-pwn"
    cfg = {
        "project_slug": "safeslug",
        "outdir": str(tmp_path / "out"),
        "project_name": "cookie_test",
        "desc": "d",
        "author": "a",
        "year": "2020",
        "license": "MIT",
        "orca_root": f'"; touch {marker}; echo "',
        "orca_yml": str(tmp_path / "basic.yml"),
        "inp_xyz": str(tmp_path / "inp.xyz"),
    }
    (tmp_path / "cookie.yml").write_text(yaml.safe_dump(cfg))
    waex.cookies.gen_base(tmp_path / "cookie.yml")
    script = next((tmp_path / "out").rglob("basejob.sh"))
    line = next(
        row
        for row in script.read_text().splitlines()
        if row.startswith("export orcadir=")
    )
    # Run only the assignment. A broken quote would create the marker.
    subprocess.run(["bash", "-c", line], check=True)
    assert not marker.exists()
    assert line.startswith("export orcadir='")


def test_nonfinite_final_energy_raises(tmp_path):
    path = _out(tmp_path, "FINAL SINGLE POINT ENERGY     -1e999\n")
    with pytest.raises(ValueError, match="not finite"):
        waio.orca._OrcaRun(path)


def test_trailing_junk_energy_is_not_truncated(tmp_path):
    path = _out(tmp_path, "FINAL SINGLE POINT ENERGY     -1.25E-02 trailing\n")
    with pytest.raises(ValueError):
        waio.orca._OrcaRun(path)


def test_scientific_energy(tmp_path):
    path = _out(tmp_path, "FINAL SINGLE POINT ENERGY     -1.25E-02\n")
    run = waio.orca._OrcaRun(path)
    np.testing.assert_almost_equal(run.fin_sp_e.magnitude, -0.0125)


def test_atom_count_ignores_trailing_integer(tmp_path):
    text = """
Number of atoms .... 3 extra 99
Number of atoms .... 1
Orbital basis set information
STO-3G
CARTESIAN COORDINATES (ANGSTROEM)
---------------------------------
H 0.0 0.0 0.0
FINAL SINGLE POINT ENERGY       -1.0
"""
    parsed = waio.orca._parse_out(_out(tmp_path, text))
    assert len(parsed.fGeom) == 1
    assert parsed.basis == "STO-3G"


_HEAD = """Number of atoms .... 2
Orbital basis set information
STO-3G
FINAL SINGLE POINT ENERGY       -1.0
"""
_CART = "CARTESIAN COORDINATES (ANGSTROEM)\n---------------------------------\n"
_PAIR = _CART + "H 0.0 0.0 0.0\nH 0.0 0.0 0.7\n"


@pytest.mark.parametrize(
    "block",
    [
        _CART + "H 0.0 0.0 0.0\n",
        _CART + "H 0.0 0.0 0.0\nH 0.0 0.0\n",
        _CART + "H 0.0 0.0 x\nH 0.0 0.0 0.7\n",
        _CART + "H 0.0 0.0 0.0\nH 0.0 0.0 0.7\nH 0.0 0.0 1.4\n",
        _CART + "H 0.0 0.0 0.0\nH 0.0 0.0 1e999\n",
    ],
)
def test_broken_coordinate_block_raises(tmp_path, block):
    path = _out(tmp_path, _HEAD + _PAIR + "\n" + block)
    with pytest.raises(ValueError, match="coordinate"):
        waio.orca._parse_out(path)


def _reader_keeps_special_labels() -> bool:
    """Whether the installed chemparseplot keeps `-` and `Mg>`."""
    from chemparseplot.parse.grammar.orca_text import (
        extract_cartesian_angstrom_blocks,
    )

    sample = (
        "CARTESIAN COORDINATES (ANGSTROEM)\n"
        "---------------------------------\n"
        "- 0.0 0.0 0.0\n"
        "Mg> 0.0 0.0 2.0\n"
    )
    blocks = extract_cartesian_angstrom_blocks(sample)
    if len(blocks) != 1:
        return False
    return [atom.symbol for atom in blocks[0]] == ["-", "Mg>"]


def test_special_atom_labels(tmp_path):
    path = _out(tmp_path, _HEAD + _CART + "- 0.0 0.0 0.0\nMg> 0.0 0.0 2.0\n")
    if _reader_keeps_special_labels():
        parsed = waio.orca._parse_out(path)
        assert [atom.atype for atom in parsed.fGeom] == ["-", "Mg>"]
    else:
        with pytest.raises(ValueError):
            waio.orca._parse_out(path)


def test_missing_blocks_raise_value_error(tmp_path):
    path = _out(tmp_path, "FINAL SINGLE POINT ENERGY       -1.0\n")
    run = waio.orca._OrcaRun(path)
    with pytest.raises(ValueError):
        run.single_population_analysis()
    with pytest.raises(ValueError):
        run.ir_spec()
    with pytest.raises(ValueError):
        run.vpt2_transitions()
    with pytest.raises(ValueError):
        run.single_energy_surface("SCF Energy")


def test_nonfinite_surface_raises(tmp_path):
    text = """
There will be 1 energy evaluations
FINAL SINGLE POINT ENERGY       -1.0
The Calculated Surface using the SCF energy
0.50 nan
"""
    run = waio.orca._OrcaRun(_out(tmp_path, text))
    with pytest.raises(
        ValueError,
        match=re.escape(
            "Cannot read '0.50 nan' as a row of the surface table"
        )
        + "|"
        + re.escape(
            "0 of 1 points: the table is cut off or holds a non-finite value"
        ),
    ):
        run.single_energy_surface("SCF Energy", npoints=1)


def test_single_population_method_exists():
    src = Path(__file__).parent / "io" / "orca" / "singles" / "test_sp" / "orca_qcisdt.out"
    run = waio.orca._OrcaRun(src)
    frame = run.mult_population_analysis(["Mulliken"])
    assert len(frame) == 4
    assert set(frame.population) == {"Mulliken"}


def test_htst_rejects_missing_positive_frequencies(tmp_path):
    text = """
FINAL SINGLE POINT ENERGY       -1.0

-----------------------
VIBRATIONAL FREQUENCIES
-----------------------

   0:         0.00 cm**-1

"""
    paths = []
    for name in ("prod", "react", "ts"):
        paths.append(_out(tmp_path / name, text))
    with pytest.raises(ValueError, match="positive vibrational"):
        waio.orca.calc_htst(paths[0], paths[1], paths[2], 298.15)


def test_missing_dotdict_key_is_typed():
    import wailord._utils as utils

    assert hasattr(utils, "MissingVariableError")
    with pytest.raises(utils.MissingVariableError):
        utils.DotDict({}).missing


def test_malformed_xyz_coordinate_rejected(tmp_path):
    path = tmp_path / "bad.xyz"
    path.write_text("1\n\nH 0 0 nan\n")
    with pytest.raises(ValueError, match="non-finite"):
        waio.xyz.coord_block(path)
