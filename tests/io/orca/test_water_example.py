"""Compare the public water example with the final energies in the files."""

import runpy
from pathlib import Path

import pytest


def test_water_example(monkeypatch, capsys):
    root = Path(__file__).resolve().parents[3]
    monkeypatch.chdir(root)
    runpy.run_path(str(root / "docs/examples/read_water.py"))
    count, *rows = capsys.readouterr().out.splitlines()
    assert count == "14 states"
    assert len(rows) == 14
    by_state = {}
    for row in rows:
        charge, spin, energy, unit = row.split()
        assert unit == "hartree"
        by_state[int(charge), spin] = float(energy)
    assert len(by_state) == 14
    for charge in (0, 2):
        folder = (
            root / "tests/io/orca/test_spin/water/wailordFold/O1H2_water/UHF"
        )
        log = folder / f"spin_{charge}1/SP/3-21G/orca.out"
        value = float(
            log.read_text().rsplit("FINAL SINGLE POINT ENERGY", 1)[1].split()[0]
        )
        assert by_state[charge, "singlet"] == pytest.approx(
            value, abs=5e-13, rel=0
        )
