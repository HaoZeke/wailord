"""Vibrations, spectra and populations of single outputs and of experiments."""

from pathlib import Path

import pytest

import wailord.io as waio

EXPERIMENTS = Path(__file__).parent / "test_io"

# From the first and the last step of an optimisation of hydrogen bromide with
# UHF/3-21G in ORCA 6.1.0
POPULATIONS = """
--------------------------------------------
MULLIKEN ATOMIC CHARGES AND SPIN POPULATIONS
--------------------------------------------
   0 Br:   -0.094522    0.000000
   1 H :    0.094522    0.000000
Sum of atomic charges         :    0.0000000
Sum of atomic spin populations:    0.0000000

FINAL SINGLE POINT ENERGY     -2560.615044610154

--------------------------------------------
MULLIKEN ATOMIC CHARGES AND SPIN POPULATIONS
--------------------------------------------
   0 Br:   -0.098487    0.000000
   1 H :    0.098487    0.000000
Sum of atomic charges         :    0.0000000
Sum of atomic spin populations:    0.0000000

FINAL SINGLE POINT ENERGY     -2560.615499766017
"""


def _write(tmp_path, text):
    path = tmp_path.joinpath("hbr", "UHF", "spin_01", "OPT", "3-21G", "orca.out")
    path.parent.mkdir(parents=True)
    path.write_text(text)
    return waio.orca._OrcaRun(path)


def test_vibrations_of_an_experiment():
    """The frequencies and the spectrum of a run are two tables of one output"""
    theory = ["HF", "MP2", "B3LYP"]
    expt = waio.orca.orcaExp(EXPERIMENTS / "ir_spec", order_theory=theory)
    modes = expt.get_vib_freq()
    # Three for each atom of CH4, CO2, CH2O and H2O
    assert len(modes) == len(theory) * 3 * (5 + 3 + 4 + 3)
    run = ["slug", "theory", "Mode"]
    both = expt.get_ir_spec().merge(modes, on=run, suffixes=("_ir", ""))
    assert len(both) == 63
    assert (both.freq_ir.pint.m == both.freq.pint.m).all()
    assert not modes.imaginary.any()


def test_populations_of_each_step(tmp_path):
    table = _write(tmp_path, POPULATIONS).single_population_analysis("Mulliken")
    assert table.to_dict("list") == {
        "anum": [0, 1, 0, 1],
        "atype": ["Br", "H", "Br", "H"],
        "pcharge": [-0.094522, 0.094522, -0.098487, 0.098487],
        "pspin": [0.0, 0.0, 0.0, 0.0],
        "step": [1, 1, 2, 2],
        "population": ["Mulliken"] * 4,
    }


def test_atoms_are_numbers_with_one_step_and_with_more():
    expt = waio.orca.orcaExp(
        EXPERIMENTS / "multxyz_pop", order_theory=["UHF", "UKS BLYP", "UKS B3LYP"]
    )
    table = expt.get_population()
    assert set(table.anum) == {0, 1, 2, 3, 4}
    assert set(table.step) == {1, 2}


@pytest.mark.parametrize(
    "text, message",
    [
        (POPULATIONS[: POPULATIONS.rindex("   1 H :")], "different numbers of atoms"),
        (POPULATIONS.replace("0.098487", "nan"), "not finite"),
    ],
    ids=["cut_off", "nan"],
)
def test_population_with_a_bad_step_is_refused(tmp_path, text, message):
    with pytest.raises(ValueError, match=f"{message}.*orca.out"):
        _write(tmp_path, text).single_population_analysis("Mulliken")


def test_run_without_the_tables(tmp_path):
    run = _write(tmp_path, POPULATIONS)
    for read in (run.vib_freq, run.ir_spec, run.vpt2_transitions):
        with pytest.raises(ValueError, match="orca.out"):
            read()
    with pytest.raises(ValueError, match="orca.out"):
        run.single_population_analysis("Loewdin")
    with pytest.raises(NotImplementedError):
        run.single_population_analysis("Hirshfeld")
