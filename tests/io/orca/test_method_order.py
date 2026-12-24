"""Ordering the results keeps every observed basis and method label."""

from pathlib import Path

from wailord.io.orca import genEBASet, orcaExp


DATA = Path(__file__).parent / "test_io"


def test_unlisted_method_in_geometry_table():
    table = genEBASet(DATA / "singlet")
    assert set(table.theory) == {"RHF"}


def test_order_only_ranks_the_known_labels():
    first = ["UKS BLYP"]
    run = orcaExp(DATA / "multxyz_pop", order_theory=first, order_basis=["3-21G"])
    table = run.get_population()
    assert list(table.theory.unique()) == ["UKS BLYP", "UHF", "UKS B3LYP"]
    assert set(table.basis) == {"aug-cc-pVTZ"}
    assert list(table.basis.cat.categories) == ["3-21G", "aug-cc-pVTZ"]
    assert first == ["UKS BLYP"]
