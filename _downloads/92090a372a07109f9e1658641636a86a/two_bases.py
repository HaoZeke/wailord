"""Generate two single-point inputs without submitting either calculation."""

from pathlib import Path

from wailord.io.inp import inpGenerator

Path("h2.xyz").write_text("""2
Hydrogen molecule, distances in angstroms
H 0.0 0.0 0.00
H 0.0 0.0 0.74
""")
Path("basejob.sh").write_text("#!/bin/sh\n# ORCA_CALCULATION\n")
Path("orca.yml").write_text("""qc:
  active: true
  style: [RHF]
  calculations: [SP]
  basis_sets: [3-21G, 6-31G]
xyz: h2.xyz
spin: ["0 1"]
extra: null
jobscript: basejob.sh
""")

inpGenerator("orca.yml").parse_yml()
inputs = sorted(Path("wailordFold").rglob("orca.inp"))
assert len(inputs) == 2
for path, basis in zip(inputs, ("3-21G", "6-31G")):
    lines = path.read_text().splitlines()
    assert lines[0] == f"!RHF {basis} SP"
    assert "*xyz 0 1" in lines
    print(path, lines[0])
