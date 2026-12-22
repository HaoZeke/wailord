"""Charge and multiplicity in the configuration, the folder and the output."""

import re

import pytest

import wailord.io as waio

# Final energy (hartree) that ORCA 6.1.0 printed for each state of the tree
WATER = {
    (0, "singlet"): -75.585401368678,
    (1, "doublet"): -75.198306687472,
    (0, "triplet"): -75.317469942267,
    (1, "quartet"): -74.731844784122,
    (0, "quintet"): -74.883785209688,
    (1, "sextet"): -74.109560314328,
    (0, "septet"): -73.518871004173,
    (1, "octet"): -72.207818214331,
    (0, "nonet"): -71.764162201362,
    (1, "10-plet"): -51.092231820580,
    (0, "11-plet"): -50.803593243673,
    (-1, "12-plet"): -49.872856861421,
    (-1, "doublet"): -75.333796381076,
    (2, "singlet"): -74.154407545280,
}


######################
# Names and spelling #
######################


def test_multiplicity_names():
    names = "singlet doublet triplet quartet quintet sextet septet octet nonet"
    assert [waio.spin.multiplicity_name(m) for m in range(1, 10)] == names.split()
    assert waio.spin.multiplicity_name(12) == "12-plet"
    with pytest.raises(ValueError):
        waio.spin.multiplicity_name(0)


@pytest.mark.parametrize(
    "folder, states",
    [
        ("spin_01", [(0, 1)]),
        ("spin_-12", [(-1, 2)]),
        ("spin_011", [(0, 11)]),
        ("spin_110", [(1, 10)]),
        ("spin_112", [(1, 12), (11, 2)]),
        ("spin_-112", [(-1, 12), (-11, 2)]),
        ("spin_10", []),  # no multiplicity 0
        ("spin_1", []),
        ("spin_1 2", []),
        ("SP", []),
    ],
)
def test_readings_of_a_folder(folder, states):
    assert waio.spin.directory_states(folder) == states


@pytest.mark.parametrize(
    "text, state",
    [
        ("0 1", (0, 1)),
        ("-1 2", (-1, 2)),
        ("+1 2", (1, 2)),
        ("1  12", (1, 12)),
        ("01", (0, 1)),
    ],
)
def test_configured_spins(text, state):
    assert waio.spin.configured_state(text) == state


@pytest.mark.parametrize("text", ["112", "1 0", "0", "0 -1", "0 1 2", "a b", "", 1])
def test_unusable_spins_are_refused(text):
    with pytest.raises(ValueError, match="charge multiplicity"):
        waio.spin.configured_state(text)


###########
# Outputs #
###########


def test_states_of_water(datadir):
    """Compared with the charge and the ideal S of the determinant in the file"""
    read = {}
    for path in (datadir / "water").rglob("orca.out"):
        text = path.read_text()
        charge = int(re.search(r"Total Charge +Charge +\.+ +(-?\d+)", text)[1])
        ideal = float(re.search(r"Ideal value S\*\(S\+1\) for S=([\d.]+)", text)[1])
        run = waio.orca._parse_out(path)
        assert run.charge == charge
        assert run.spin == waio.spin.multiplicity_name(int(2 * ideal + 1))
        read[run.charge, run.spin] = run.final_energy.magnitude
    assert read == WATER


def test_table_of_states(datadir):
    table = waio.orca.genEBASet(datadir / "water", deci=12)
    states = list(zip(table.charge, table.spin))
    assert dict(zip(states, [e.magnitude for e in table.final_energy])) == WATER
    # Within one theory and basis the rows follow the names of the folders
    folders = sorted(p.name for p in (datadir / "water").rglob("spin_*"))
    names = [waio.spin.multiplicity_name(m) for m in range(1, 13)]
    assert [f"spin_{q}{names.index(name) + 1}" for q, name in states] == folders


def test_broken_symmetry_run_keeps_its_state(datadir):
    """Its SCF settings print the multiplicity of the high-spin reference"""
    (path,) = (datadir / "broken_symmetry").rglob("orca.out")
    assert re.search(r"Multiplicity +Mult +\.+ +3\n", path.read_text())
    run = waio.orca._parse_out(path)
    assert (run.charge, run.spin) == (0, "singlet")


def test_folder_of_another_state_is_refused(datadir):
    (style,) = (datadir / "water").rglob("UHF")
    (style / "spin_12").rename(style / "spin_13")
    with pytest.raises(ValueError, match="multiplicity 2.*spin_13"):
        waio.orca._parse_out(style / "spin_13" / "SP" / "3-21G" / "orca.out")


@pytest.mark.parametrize(
    "line",
    ["*xyz 1 2", "* xyz 1 2", "*xyzfile 1 2 cation.xyz", "* int  1  2", "*gzmt 1 2"],
)
def test_coordinate_lines(line):
    echo = f"|  1> !UHF\n|  2> # *xyz 0 3\n| 10> {line}\n"
    assert waio.orca._spin_state(echo, "spin_12") == (1, 2)


def test_last_job_counts():
    """As for the final energy"""
    echo = "|  2> *xyz 0 1\n|  3> He 0 0 0\n|  4> *\n|  5> $new_job\n|  7> *xyz 1 2\n"
    assert waio.orca._spin_state(echo, "spin_12") == (1, 2)


def test_folder_decides_when_the_input_is_not_repeated():
    assert waio.orca._spin_state("", "spin_-12") == (-1, 2)
    with pytest.raises(ValueError, match="spin_112"):
        waio.orca._spin_state("", "spin_112")
