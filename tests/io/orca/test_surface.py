"""Energy surfaces: the tables that ORCA prints for one scanned coordinate."""

import re
from pathlib import Path

import numpy as np
import pytest

import wailord.io as waio

BOND = [
    (1.3, -2560.60635235),
    (1.4, -2560.61504461),
    (1.5, -2560.61381915),
]
DIHEDRAL = [
    (-180.0, -149.94581982),
    (-150.0, -149.94571081),
    (-120.0, -149.94486261),
]


def _run(tree):
    (path,) = tree.rglob("orca.out")
    return waio.orca._OrcaRun(path)


def _write(tmp_path, text):
    path = tmp_path.joinpath("h2", "UHF", "spin_01", "SP", "3-21G", "orca.out")
    path.parent.mkdir(parents=True)
    path.write_text("FINAL SINGLE POINT ENERGY       -1.0\n" + text)
    return waio.orca._OrcaRun(path)


@pytest.mark.parametrize(
    "tree, label, points",
    [
        ("bond", "Actual Energy", BOND),
        ("bond", "SCF Energy", BOND),
        ("dihedral", "Actual Energy", DIHEDRAL),
        ("dihedral", "SCF Energy", DIHEDRAL),
        ("one_point", "Actual Energy", [(0.7, -1.12199495)]),
        ("one_point", "SCF Energy", [(0.7, -1.12199495)]),
        (
            "autoci",
            "SCF Energy",
            [
                (0.6, -1.10472133),
                (0.7, -1.12199495),
                (0.8, -1.12021281),
                (0.9, -1.10836349),
            ],
        ),
        (
            "autoci",
            "AUTOCI",
            [
                (0.6, -1.12693046),
                (0.7, -1.14606202),
                (0.8, -1.14639979),
                (0.9, -1.13710765),
            ],
        ),
    ],
)
def test_surface_as_printed(datadir, tree, label, points):
    surface = _run(datadir / tree).single_energy_surface(label)
    assert list(surface.columns) == ["bond_length", label]
    np.testing.assert_array_equal(surface.to_numpy(), points)


def test_mp2_surface():
    """An MP2 point ends with its MP2 energy, printed to 12 decimals"""
    tree = Path(__file__).parent / "test_io" / "multiword_energy"
    outputs = list(tree.rglob("*MP2/**/orca.out"))
    assert len(outputs) == 2
    for path in outputs:
        surface = waio.orca._OrcaRun(path).mult_energy_surface(["MP2", "SCF Energy"])
        final = waio.orca._final_energies(path.read_text())
        # The tables have 8 decimals: half a unit of the last one, and the
        # representation error of the numbers
        np.testing.assert_allclose(surface["MP2"], final, rtol=0, atol=5e-9 + 1e-15)
        assert (surface["MP2"] < surface["SCF Energy"]).all()


def test_relaxed_scan_of_an_experiment(datadir):
    surface = waio.orca.orcaExp(datadir / "bond").get_energy_surface()
    points = surface[["bond_length", "Actual Energy", "SCF Energy"]].to_numpy()
    np.testing.assert_array_equal(points, [(x, e, e) for x, e in BOND])
    assert set(surface.slug) == {"Br1H1_hbr"}


def test_each_label_has_its_own_table(tmp_path):
    """One heading begins with another one, so the order of the tables matters"""
    names = list(waio.orca.SURFACES.values())
    text = "There will be    2 energy evaluations\n" + "".join(
        f"The Calculated Surface using the {name}\n"
        f"   0.70000000  -{num}.00000000\n   0.80000000  -{num}.50000000\n\n"
        for num, name in enumerate(names[::-1])
    )
    run = _write(tmp_path, text)
    for num, label in enumerate(list(waio.orca.SURFACES)[::-1]):
        energies = run.single_energy_surface(label)[label]
        assert energies.tolist() == [-num, -num - 0.5]


def test_unreadable_table_does_not_give_the_next_one(tmp_path):
    text = """
There will be    1 energy evaluations
The Calculated Surface using the MDCI energy
   0.70000000   nan

The Calculated Surface using the MDCI energy minus triple correction
   0.70000000  -1.00000000

"""
    run = _write(tmp_path, text)
    with pytest.raises(
        ValueError,
        match=re.escape(
            "Cannot read '0.70000000   nan' as a row of the surface table"
        )
        + "|"
        + re.escape(
            "0 of 1 points: the table is cut off or holds a non-finite value"
        ),
    ):
        run.single_energy_surface("MDCI")


@pytest.mark.parametrize(
    "row, instead, pattern",
    [
        ("   1.50000000 -2560.61381915\n", "", "2 of 3 points"),
        (
            "   1.40000000 -2560.61504461\n",
            "   1.40000000           nan\n",
            "nan",
        ),
    ],
)
def test_incomplete_table_is_refused(datadir, row, instead, pattern):
    run = _run(datadir / "bond")
    text = run.ofile.read_text()
    assert text.count(row) == 2
    run.ofile.write_text(text.replace(row, instead))
    if pattern == "nan":
        pattern = (
            re.escape(
                f"Cannot read '{instead.strip()}' as a row of the surface table"
            )
            + "|"
            + re.escape(
                "1 of 3 points: the table is cut off "
                "or holds a non-finite value"
            )
        )
    with pytest.raises(ValueError, match=pattern):
        run.single_energy_surface()


def test_two_coordinates_are_refused(datadir):
    with pytest.raises(ValueError, match="2 coordinates"):
        _run(datadir / "two_coordinates").single_energy_surface()


def test_two_scans_are_refused(datadir):
    run = _run(datadir / "bond")
    run.ofile.write_text(run.ofile.read_text() * 2)
    with pytest.raises(ValueError, match="found 2"):
        run.single_energy_surface()


@pytest.mark.parametrize("labels", ["Actual Energy", ["Actual Energy", "SCF Energy"]])
def test_npoints_holds_for_every_surface(datadir, labels):
    run = _run(datadir / "bond")
    assert len(run.mult_energy_surface(labels, npoints=3)) == 3
    with pytest.raises(ValueError, match="3 of 4 points"):
        run.mult_energy_surface(labels, npoints=4)
