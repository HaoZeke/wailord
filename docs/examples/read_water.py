"""Read the example water runs from the root of the Wailord checkout."""

from pathlib import Path

from wailord.io.orca import genEBASet

root = Path("tests/io/orca/test_spin/water")
if not root.is_dir():
    raise SystemExit(
        "Run from the Wailord checkout containing the sample outputs."
    )

table = genEBASet(root, deci=12)
print(f"{len(table)} states")
for charge, spin, energy in zip(table.charge, table.spin, table.final_energy):
    print(
        f"{charge:2d} {spin:>8s} {energy.to('hartree').magnitude:.12f} hartree"
    )
