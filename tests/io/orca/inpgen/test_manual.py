"""Use the installation example and inspect generated input, without running ORCA."""

from pathlib import Path
import runpy

from wailord.io.inp import inpGenerator


EXAMPLE = Path(__file__).resolve().parents[4] / "docs/examples/two_bases.py"


def test_first_calculation(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(EXAMPLE))
    root = tmp_path / "wailordFold" / "H2_h2" / "RHF" / "spin_01" / "SP"
    for basis in ("3-21G", "6-31G"):
        job = root / basis
        assert f"{basis}_RHF" in (job / "basejob.sh").read_text()
        assert (job / "orca.inp").read_text().splitlines()[0] == f"!RHF {basis} SP"
    assert (tmp_path / "harness.sh").is_file()


def test_basis_and_spin_are_preserved(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "h2.xyz").write_text("2\nHydrogen\nH 0 0 0\nH 0 0 0.74\n")
    (tmp_path / "basejob.sh").write_text("#!/bin/sh\n")
    config = tmp_path / "orca.yml"
    config.write_text("""qc:
  active: true
  style: [UHF]
  calculations: [SP]
  basis_sets: [def2-SVP, 6-31+G*]
xyz: h2.xyz
spin: ["-1 2"]
extra: null
jobscript: basejob.sh
""")
    inpGenerator(config).parse_yml()
    jobs = {path.parent.name: path.read_text() for path in tmp_path.rglob("orca.inp")}
    assert set(jobs) == {"def2-SVP", "6-31PG8"}
    assert jobs["def2-SVP"].startswith("!UHF def2-SVP SP\n")
    assert jobs["6-31PG8"].startswith("!UHF 6-31+G* SP\n")
    assert all("*xyz -1 2" in text.splitlines() for text in jobs.values())
