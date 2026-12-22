# -*- coding: utf-8 -*-
"""ORCA output helpers for wailord experiment workflows.

Final single-point energy extraction prefers the chemparseplot grammar track
(``chemparseplot.parse.grammar`` / ``chemparseplot.api.parse_orca_final_energy``)
when available. Energy surfaces, IR/VPT2, and experiment tables remain here for
batch shell use. Prefer chemparseplot for new parse/plot call sites; prefer
pychum for new input generation (see ``wailord.io.inp`` deprecation).

Example:
    See the tests for more

        $ poetry run

Some more details.

Todo:
    * Make grammar
    * Make classes
    * Test the experiments more
    * Pass a list of experiments to ignore
    * Test the ordering of variables
    * Make classes for the order
    * Handle split jobs
    * Propagate exceptions instead of passing the buck with warnings
    * Setup proper logging
    * Scrape NIST Web book for spectra, properties https://webbook.nist.gov/cgi/cbook.cgi?ID=C71432&Mask=800#Electronic-Spec
    * Document more things (e.g. SP -> Single point calculation a.k.a. energy
      calculation)
    * Return interesting things

.. _Google Python Style Guide:
   http://google.github.io/styleguide/pyguide.html

"""

import numpy as np
import pandas as pd
import itertools as itertt

import math
import re
import os
import textwrap
import pint
import pint_pandas
import warnings

from pathlib import Path
from functools import reduce
from collections import namedtuple, OrderedDict
from operator import itemgetter
from pandas.api.types import CategoricalDtype
import yaml

from wailord.io.spin import directory_name, directory_states, multiplicity_name

# Pint setup — prefer chemparseplot.units (suite owner); local fallback only.
PA_ = pint_pandas.PintArray
try:
    from chemparseplot.units import ureg, Q_
except ImportError:  # pragma: no cover
    ureg = pint.UnitRegistry()
    Q_ = ureg.Quantity
    ureg.define("kcal_mol = kcal / 6.02214076e+23 = kcm")
pint_pandas.PintType.ureg = ureg

inpcart = namedtuple("inpcart", "atype x y z")
orcaout = namedtuple(
    "orcaout", "final_energy fGeom basis filename system charge spin theory"
)

ORDERED_THEORY = ["HF", "UHF", "QCISD", "CCSD", "QCISD(T)", "CCSD(T)"]

ORDERED_BASIS = [
    "STO-3G",
    "3-21G",
    "6-31G",
    "6-311G",
    "6-311G*",
    "6-311G**",
    "6-311++G**",
    "6-311++G(2d,2p)",
    "6-311++G(2df,2pd)",
    "6-311++G(3df,3pd)",
]

OUT_REGEX = {
    "cartesian_coord": re.compile(r"CARTESIAN\s*COORDINATES\s*\(ANGSTROEM\)\s*"),
    "final_single_point_e": re.compile(
        r"(?m)^[^\n]*FINAL SINGLE POINT ENERGY[ \t]+"
        r"([+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)[ \t]*$"
    ),
    "basis_set": re.compile(r"Orbital\s*basis\s*set\s*information"),
    "MDCI": re.compile(r"The\s*Calculated\s*Surface\s*using\s*the\s*MDCI\s*energy\n"),
    "MDCI w/o Triples": re.compile(
        r"The Calculated Surface using the MDCI energy minus triple correction\s*"
    ),
    "Actual Energy": re.compile(r"The Calculated Surface using the 'Actual Energy'"),
    "SCF Energy": re.compile(r"The Calculated Surface using the SCF energy"),
    "energy_evals": re.compile(r"There will be\s*\d* energy evaluations"),
    "Mulliken": re.compile(r"MULLIKEN ATOMIC CHARGES"),
    "Loewdin": re.compile(r"LOEWDIN ATOMIC CHARGES"),
    "irSpectrum": re.compile(r"IR SPECTRUM"),
    "vpt2trans": re.compile(r"Fundamental transition"),
    "Vibrational Frequency": re.compile(r"VIBRATIONAL FREQUENCIES"),
}

# Anchored so a later integer on the same line cannot replace the atom count.
_NATOMS_RE = re.compile(
    r"(?m)^[ \t]*Number of atoms[ \t]+(?:\.{2,}[ \t]*)?(\d+)[ \t]*$"
)

# The coordinate line ("|  3> *xyz 1 2") of the input that ORCA repeats at the
# top of its output. The multiplicity of the SCF settings is no substitute: a
# broken-symmetry run prints the one of its high-spin reference there.
_COORDINATE_LINE_RE = re.compile(
    r"(?m)^\|[ \t]*\d+>[ \t]*\*[ \t]*[A-Za-z]+[ \t]+([+-]?\d+)[ \t]+(\d+)\b"
)


def _finite_float(value, what: str) -> float:
    """Parse ``value`` and reject NaN, infinities, and non-numeric tokens."""
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{what} is not a number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{what} is not finite")
    return number


def _final_energies(text: str) -> list[float]:
    """Every full-line final single-point energy, in document order."""
    found = []
    for raw in OUT_REGEX["final_single_point_e"].findall(text):
        found.append(_finite_float(raw, "final single point energy"))
    return found


def _resolved_final_energy(text: str) -> float:
    """Last final energy, preferring the grammar track and rejecting non-finite values."""
    suite_e = _final_energy_via_chemparseplot(text)
    if suite_e is not None:
        return _finite_float(suite_e, "final single point energy")
    found = _final_energies(text)
    if not found:
        raise ValueError("final single point energy not found")
    return found[-1]


def _n_atoms(text: str) -> int:
    """Atom count from the first well-formed ``Number of atoms`` line."""
    found = _NATOMS_RE.findall(text)
    if not found:
        raise ValueError("Number of atoms block not found")
    count = int(found[0])
    if count <= 0:
        raise ValueError("Number of atoms must be positive")
    return count


def _spin_state(text: str, directory: str) -> tuple[int, int]:
    """Charge and multiplicity of the run in ``directory``.

    The input that ORCA repeats decides, with the last job of several as for
    the final energy, and the directory must name the same state. Without that
    input the directory decides if it can be read in one way only.
    """
    asked = _COORDINATE_LINE_RE.findall(text)
    if asked:
        charge, mult = map(int, asked[-1])
        if directory_name(charge, mult) != directory:
            raise ValueError(
                f"the input has charge {charge} and multiplicity {mult}, "
                f"but the directory is {directory}"
            )
        return charge, mult
    states = directory_states(directory)
    if len(states) != 1:
        raise ValueError(
            f"no charge and multiplicity in the output, and {directory} "
            f"can stand for {states or 'none'}"
        )
    return states[0]


def _align_population_frame(frame, poptype: str):
    """Put a single-block population table in the legacy column order."""
    out = frame.copy()
    if "population" not in out.columns:
        out["population"] = poptype
    if "step" not in out.columns:
        out.insert(out.columns.get_loc("population"), "step", 1)
    preferred = ["anum", "atype", "pcharge"]
    if "pspin" in out.columns:
        preferred.append("pspin")
    preferred.extend(["step", "population"])
    rest = [col for col in out.columns if col not in preferred]
    return out.loc[:, preferred + rest]


# ------------ Refactor

def _final_energy_via_chemparseplot(text: str):
    """Return last final single-point energy (hartree Magnitude) or None."""
    try:
        from chemparseplot.parse.grammar.orca_text import parse_orca_text_summary
    except ImportError:
        return None
    summary = parse_orca_text_summary(text)
    return summary.final_energy_hartree


def _parse_out(filename, plotter=False):
    """Batch helper: one ORCA out-file → energy/geometry row for tables.

    Application single-file parse: ``chemparseplot.api.parse_orca_final_energy``
    / grammar track. Experiment multi-file assembly: ``orcaExp``.
    """
    intcreg, get_basis = itemgetter("cartesian_coord", "basis_set")(OUT_REGEX)
    text = Path(filename).read_text(encoding="utf-8", errors="replace")
    fin_energ = _resolved_final_energy(text) * ureg.hartree
    energ = _final_energies(text) if plotter is True else None
    num_species = _n_atoms(text)
    flines = text.splitlines(keepends=True)
    allAtoms = []
    basis = None
    for linum, line in enumerate(flines):
        if get_basis.search(line):
            if linum + 1 >= len(flines):
                raise ValueError(f"basis set block is truncated in {filename}")
            basis = flines[linum + 1].split()[-1]
        if intcreg.search(line):
            offset = linum + 2
            if offset + num_species > len(flines):
                raise ValueError(f"cartesian coordinate block is truncated in {filename}")
            for i in range(num_species):
                p = flines[offset + i].split()
                if len(p) < 4:
                    raise ValueError("malformed cartesian coordinate line")
                myAtom = inpcart(
                    atype=p[0],
                    x=_finite_float(p[1], "coordinate") * ureg.angstrom,
                    y=_finite_float(p[2], "coordinate") * ureg.angstrom,
                    z=_finite_float(p[3], "coordinate") * ureg.angstrom,
                )
                allAtoms.append(myAtom)
    if basis is None:
        raise ValueError(f"basis set not found in {filename}")
    if len(allAtoms) < num_species:
        raise ValueError(f"cartesian coordinates not found in {filename}")
    runinfo = getRunInfo(Path(filename).parent)
    try:
        charge, mult = _spin_state(text, runinfo["spin"])
    except ValueError as exc:
        raise ValueError(f"{exc} for {filename}") from exc
    finGeom = []
    for i in reversed(range(1, num_species + 1)):
        finGeom.append(allAtoms[-i])
    #  Creates a dictionary of the system H num O num
    systr = pd.DataFrame(finGeom).atype.value_counts().to_dict()
    # Flattens the dictionary to a list
    listdict = list(itertt.chain.from_iterable(systr.items()))
    # Flattens the list to a single string
    liststr = "".join(map(str, listdict))
    oout = orcaout(
        final_energy=fin_energ,
        fGeom=finGeom,
        basis=basis,
        filename=filename,
        system=liststr,
        charge=charge,
        spin=multiplicity_name(mult),
        theory=runinfo["theory"],
    )
    if plotter == True:
        return oout, energ
    else:
        return oout


def get_e(orcaoutdat, basis, system):
    """
    This takes in an orcaout data frame and spits out the energy
    """
    return orcaoutdat[
        (orcaoutdat.basis.isin([basis]) & (orcaoutdat.system.isin([system])))
    ]["final_energy"].to_list()[0]


def _euclidean_distance(v1, v2):
    """||v1 - v2||_2 without an external vector-geometry dependency."""
    return float(np.linalg.norm(np.asarray(v1, dtype=float) - np.asarray(v2, dtype=float)))


def _angle_deg(v12, v13):
    """Angle in degrees between two vectors (origin at shared vertex)."""
    a = np.asarray(v12, dtype=float)
    b = np.asarray(v13, dtype=float)
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    if na == 0.0 or nb == 0.0:
        raise ValueError("zero-length vector in bond-angle calculation")
    cosang = float(np.clip(np.dot(a, b) / (na * nb), -1.0, 1.0))
    return float(np.degrees(np.arccos(cosang)))


def getBL(dat, x, y, z, indi=[0, 1]):
    """Takes in a data frame of xyz coordinates and uses it to calculate the bond length"""
    v1 = np.array(
        [dat.x[indi[0]].magnitude, dat.y[indi[0]].magnitude, dat.z[indi[0]].magnitude]
    )
    v2 = np.array(
        [dat.x[indi[1]].magnitude, dat.y[indi[1]].magnitude, dat.z[indi[1]].magnitude]
    )
    return Q_(_euclidean_distance(v1, v2), x[indi[0]].units)


def getBA(dat, x, y, z, indi=[0, 1, 2]):
    """Takes in a data frame of xyz coordinates and uses it to generate the
    plane angle, indices are used such that the first is the relative center"""
    v1 = np.array(
        [dat.x[indi[0]].magnitude, dat.y[indi[0]].magnitude, dat.z[indi[0]].magnitude]
    )
    v2 = np.array(
        [dat.x[indi[1]].magnitude, dat.y[indi[1]].magnitude, dat.z[indi[1]].magnitude]
    )
    v3 = np.array(
        [dat.x[indi[2]].magnitude, dat.y[indi[2]].magnitude, dat.z[indi[2]].magnitude]
    )
    v12 = v2 - v1
    v13 = v3 - v1
    return Q_(_angle_deg(v12, v13), "degrees")


def genEBASet(
    rootdir,
    deci=3,
    latex=False,
    full=False,
    order_basis=ORDERED_BASIS,
    order_theory=ORDERED_THEORY,
):
    """Takes in a Path object, and typically returns bond angles and energies.
    Optionally returns a TeX table or a full dataset with the filenames and
    geometries. Depreciate this eventually."""
    outs = []
    # Sorted, because the rows of two spin states can have the same sort keys
    for root, dirs, files in sorted(os.walk(rootdir.resolve())):
        for filename in sorted(files):
            if "out" in filename and "slurm" not in filename:
                outs.append(_parse_out(f"{root}/{filename}"))
    outdat = pd.DataFrame(data=outs)
    basis_type = CategoricalDtype(categories=order_basis, ordered=True)
    theory_type = CategoricalDtype(categories=order_theory, ordered=True)
    outdat["basis"] = outdat["basis"].astype(basis_type)
    outdat["theory"] = outdat["theory"].astype(theory_type)
    # print(outdat.basis[0])
    # print(pd.DataFrame(outdat.fGeom[0]))
    outdat["angle"] = outdat.fGeom.apply(
        lambda geom: getBA(
            pd.DataFrame(geom),
            pd.DataFrame(geom).x,
            pd.DataFrame(geom).y,
            pd.DataFrame(geom).z,
            [0, 1, 2],
        )
    )
    outdat.sort_values(by=["theory", "basis"], ignore_index=True, inplace=True)
    outdat.final_energy = outdat.final_energy.apply(
        lambda x: np.around(x, decimals=deci)
    )
    outdat.angle = outdat.angle.apply(lambda x: np.around(x, decimals=deci))
    if latex == True:
        return outdat.drop(["filename", "fGeom"], axis=1).to_latex(
            caption="Calculated systems at all basis sets", index=True
        )
    elif full == True:
        return outdat
    else:
        outdat.drop(["filename", "fGeom"], axis=1, inplace=True)
    return outdat


# ------------- Keep ------------------


def getRunInfo(runf):
    """Determines the runtime parameters from the output path

    The implementation uses an ordered dictionary to ensure that the path
    fragments are matched to the correct keys.

    Note:
        This will only work with wailord experiments at the moment

    Args:
        run (:obj:`Path`): Runtime output path
    Returns:
        runinf (:obj:`dict`): A simple unordered dictionary of paramters
    """
    runinf = OrderedDict(
        {"basis": None, "calc": None, "spin": None, "theory": None, "slug": None}
    )
    rfparts = runf.parts
    if len(rfparts) < len(runinf):
        raise ValueError(
            f"cannot read run metadata from {runf}; "
            "expected slug/theory/spin/calc/basis directories"
        )
    for num, od in enumerate(runinf, start=1):
        runinf[od] = rfparts[-num]
    runinf["basis"] = runinf["basis"].replace("PP", "++").replace("8", "*")
    runinf["theory"] = runinf["theory"].replace("_", " ")
    return dict(runinf)


def calc_htst(product, reactant, transition_state, temperature):
    """Calculates the HTST rate constant.

    This is calculated as:

    .. math::
       k^{HTST}  = \frac{∏_{i=1 … N}𝜈ᵢ}{∏_{j=1 … N-1}𝜈ⱼ^‡}e^{\frac{-𝛥E}{k_BT}}

    Where
    * :math:`𝜈ᵢ` are the final/initial state vibrational frequencies and
      :math:`𝜈ⱼ^‡` are the vibrational frequencies at the saddle point
    * :math:`𝛥E` is the difference between the energy of the state and the
      saddle point :math:`𝛥E=V_{saddle}-V_{other}`

    It is important to note that the :math:`k_f` and :math:`k_b` are relative
    measures and the rate constant is the ratio of the two. In some cases it
    might be necessary to weigh the results by the magnitude of 'c'

    Args:
        product: Path or ``_OrcaRun`` for the product frequency job
        reactant: Path or ``_OrcaRun`` for the reactant frequency job
        transition_state: Path or ``_OrcaRun`` for the TS frequency job
        temperature (`float`): Temperature in kelvin

    Returns:
        Forward and backward rate constants (pint quantities)
    """
    def _run(x):
        return x if isinstance(x, _OrcaRun) else _OrcaRun(Path(x))

    product = _run(product)
    reactant = _run(reactant)
    transition_state = _run(transition_state)
    if not math.isfinite(float(temperature)) or float(temperature) <= 0.0:
        raise ValueError("temperature must be positive and finite")
    prod = product.vib_freq()
    react = reactant.vib_freq()
    ts = transition_state.vib_freq()
    ppnum = prod.freq.loc[~(prod.freq <= 0)].to_numpy()
    reactnum = react.freq.loc[~(react.freq <= 0)].to_numpy()
    tsdenom = ts.freq.loc[~(ts.freq <= 0)].to_numpy()
    if ppnum.size == 0 or reactnum.size == 0 or tsdenom.size == 0:
        raise ValueError(
            "HTST requires positive vibrational frequencies for the "
            "reactant, product, and transition state"
        )
    temp = Q_(temperature, "K")
    # FIXME: Should this be the ureg.speed_of_light instead?
    conv = Q_(1, "m/s")
    preProd = ppnum.prod() / tsdenom.prod()
    preReact = reactnum.prod() / tsdenom.prod()
    delProd = transition_state.fin_sp_e - product.fin_sp_e
    delReact = transition_state.fin_sp_e - reactant.fin_sp_e
    prodExp = -1 * (delProd / (ureg.boltzmann_constant * temp))
    reactExp = -1 * (delReact / (ureg.boltzmann_constant * temp))
    kf = (preProd * conv).to_base_units() * np.exp(prodExp.to_base_units())
    kb = (preReact * conv).to_base_units() * np.exp(reactExp.to_base_units())
    return (kf, kb)


class orcaExp:
    """The class meant to handle experiments generated with wailord.

    The general concept is that this is meant to work with the setup wailord
    generates. Remember to use `df.round()` for pretty printing!
    """

    def __init__(
        self, expfolder, deci=3, order_basis=ORDERED_BASIS, order_theory=ORDERED_THEORY
    ):
        """Initializes base parameters


        Args:
            expfolder (:obj:`Path`): Output path to the generated wailord experiment
            order_basis (:obj:`list`, optional): An ordered list for the basis
                sets. Defaults to `ORDERED_BASIS`
            order_theory (:obj:`list`, optional): An ordered list for the basis
                sets. Defaults to `ORDERED_THEORY`. Unlike `order_basis` is can
                vary significantly across experiments.
        """
        self.inpconf = None  #: Populated by `handle_exp`
        self.orclist = None  #: Populated by `handle_exp`
        self.order_basis = order_basis
        self.order_theory = order_theory
        self.handle_exp(expfolder)

    def __repr__(self):
        string = f"""
        Experiment: {self.inpconf}
        Outputs: {self.orclist}
        Ordered Theory: {self.order_theory}
        Ordered Basis: {self.order_basis}
        """
        return textwrap.dedent(string)

    def handle_exp(self, efol):
        """Populates the internal file variables from the path

        Alert:
             This is *not* meant to be called by the user!!!!

        Args:
            efol (:obj:`Path`): Output path

        """
        fnames = []
        orca_config_path = Path(efol) / "orca.yml"
        with orca_config_path.open(mode="r") as ymlfile:
            self.inpconf = yaml.safe_load(ymlfile)
        for root, dirs, files in os.walk(efol.resolve()):
            for filename in files:
                if "out" in filename and "slurm" not in filename:
                    fnames.append(Path(f"{root}/{filename}"))
        self.orclist = fnames
        return

    def get_final_sp_energy(self):
        """Returns a datframe of only the final single point energies

        Proxies calls to the per-output `_OrcaRun` adapter over a series of generated files

        Args:
            None

        Returns:
            pd.DataFrame: Returns a data frame of final energies
        """
        edatl = []
        for runf in self.orclist:
            runorc = _OrcaRun(runf).final_sp_e()
            edatl.append(runorc)
        fe = pd.DataFrame(edatl)
        basis_type = CategoricalDtype(categories=self.order_basis, ordered=True)
        theory_type = CategoricalDtype(categories=self.order_theory, ordered=True)
        fe["basis"] = fe["basis"].astype(basis_type)
        fe["theory"] = fe["theory"].astype(theory_type)
        fe.sort_values(
            by=["theory", "basis", "final_sp_energy"], ignore_index=True, inplace=True
        )
        return fe

    def get_ir_spec(self):
        """Returns a datframe of the "ir spectrum"

        Proxies calls to the per-output `_OrcaRun` adapter over a series of generated files

        Args:
            None

        Returns:
            pd.DataFrame: Returns a data frame of frequencies
        """
        vdatl = []
        for runf in self.orclist:
            runorc = _OrcaRun(runf).ir_spec()
            vdatl.append(runorc)
        ve = pd.concat(vdatl, axis=0)
        ve = ve.drop_duplicates()
        basis_type = CategoricalDtype(categories=self.order_basis, ordered=True)
        theory_type = CategoricalDtype(categories=self.order_theory, ordered=True)
        ve["basis"] = ve["basis"].astype(basis_type)
        ve["theory"] = ve["theory"].astype(theory_type)
        ve.sort_values(by=["theory", "basis"], ignore_index=True, inplace=True)
        return ve

    def get_vib_freq(self):
        """Returns a datframe of the vibrational modes

        Proxies calls to the per-output `_OrcaRun` adapter over a series of generated files

        Args:
            None

        Returns:
            pd.DataFrame: Returns a data frame of frequencies
        """
        vdatl = []
        for runf in self.orclist:
            runorc = _OrcaRun(runf).vib_freq()
            vdatl.append(runorc)
        ve = pd.concat(vdatl, axis=0)
        ve = ve.drop_duplicates()
        basis_type = CategoricalDtype(categories=self.order_basis, ordered=True)
        theory_type = CategoricalDtype(categories=self.order_theory, ordered=True)
        ve["basis"] = ve["basis"].astype(basis_type)
        ve["theory"] = ve["theory"].astype(theory_type)
        ve.sort_values(by=["theory", "basis"], ignore_index=True, inplace=True)
        return ve

    def get_vpt2_transitions(self):
        """Returns a datframe of the fundamental transitions table

        Proxies calls to the per-output `_OrcaRun` adapter over a series of generated files

        Args:
            None

        Returns:
            pd.DataFrame: Returns a data frame of frequencies
        """
        vdatl = []
        for runf in self.orclist:
            runorc = _OrcaRun(runf).vpt2_transitions()
            vdatl.append(runorc)
        ve = pd.concat(vdatl, axis=0)
        ve = ve.drop_duplicates()
        basis_type = CategoricalDtype(categories=self.order_basis, ordered=True)
        theory_type = CategoricalDtype(categories=self.order_theory, ordered=True)
        ve["basis"] = ve["basis"].astype(basis_type)
        ve["theory"] = ve["theory"].astype(theory_type)
        ve.sort_values(by=["theory", "basis"], ignore_index=True, inplace=True)
        return ve

    def get_energy_surface(self, etype=["Actual Energy", "SCF Energy"]):
        """Populates an energy surface dataframe

        This essentially walks over the generated set of files, and fills out
        calls to the per-output `_OrcaRun` adapter.

        Args:
            etype (:obj:`list` of :obj:`str`, optional): This is passed to the base
            `OrcaVis` class call

        Returns:
            pd.DataFrame: Returns a data frame of etype energies

        """
        if type(etype) == str:
            etype = [etype]
        edatl = []
        for runf in self.orclist:
            runsurf = _OrcaRun(runf).mult_energy_surface(etype=etype)
            edatl.append(runsurf)
        edat = pd.concat(edatl, axis=0)
        edat = edat.drop_duplicates()
        basis_type = CategoricalDtype(categories=self.order_basis, ordered=True)
        theory_type = CategoricalDtype(categories=self.order_theory, ordered=True)
        edat["basis"] = edat["basis"].astype(basis_type)
        edat["theory"] = edat["theory"].astype(theory_type)
        edat.sort_values(
            by=["theory", "basis", "bond_length"], ignore_index=True, inplace=True
        )
        return edat

    def get_population(self, poptype=["Mulliken", "Loewdin"], /):
        """Populates a population dataframe

        This essentially walks over the generated set of files, and fills out
        calls to the per-output `_OrcaRun` adapter.

        Args:
            poptype (:obj:`list` of :obj:`str`, optional): This is passed to the base
            `OrcaVis` class call

        Returns:
            pd.DataFrame: Returns a data frame of etype energies

        """
        if type(poptype) == str:
            poptype = [poptype]
        popdatl = []
        for runf in self.orclist:
            runsurf = _OrcaRun(runf).mult_population_analysis(poptype)
            popdatl.append(runsurf)
        popdat = pd.concat(popdatl, axis=0)
        popdat = popdat.drop_duplicates()
        basis_type = CategoricalDtype(categories=self.order_basis, ordered=True)
        theory_type = CategoricalDtype(categories=self.order_theory, ordered=True)
        popdat["basis"] = popdat["basis"].astype(basis_type)
        popdat["theory"] = popdat["theory"].astype(theory_type)
        popdat.sort_values(by=["theory", "basis"], ignore_index=True, inplace=True)
        return popdat

    def visit_meta(self, node, visited_children):
        """Returns the overall output."""
        self.meta = node.text
        return node.text

    def visit_coord_block(self, node, visited_children):
        """Makes a dict of the section (as key) and the key/value pairs."""
        cb = node.text.split("\n")
        for i, aline in enumerate(cb):
            each = aline.split()
            cb[i] = "    ".join(each)
        self.coord_block = "\n".join(cb)
        # Could have also just returned and assigned node.text
        return node.text



def _vib_via_chemparseplot(path):
    try:
        from chemparseplot.parse.orca.freq import parse_orca_vibrational_frequencies
    except ImportError:
        return None
    modes = parse_orca_vibrational_frequencies(path)
    if not modes:
        return None
    import pandas as pd
    rows = [
        {"Mode": m.mode, "freq": m.freq_cm1, "imaginary": m.imaginary}
        for m in modes
    ]
    vdat = pd.DataFrame(rows)
    try:
        vdat["freq"] = vdat["freq"].astype("pint[cm_1]")
    except Exception:
        pass
    return vdat


def _vpt2_via_chemparseplot(path):
    try:
        from chemparseplot.parse.orca.vpt2 import parse_orca_vpt2_fundamentals
    except ImportError:
        return None
    try:
        rows = parse_orca_vpt2_fundamentals(path)
    except ValueError:
        return None
    import pandas as pd
    vdat = pd.DataFrame(
        [
            {
                "Mode": r.mode,
                "harmonic_freq": r.harmonic_cm1,
                "vpt2_freq": r.vpt2_cm1,
                "freq_diff": r.diff_cm1,
            }
            for r in rows
        ]
    )
    for col in ("harmonic_freq", "vpt2_freq", "freq_diff"):
        try:
            vdat[col] = vdat[col].astype("pint[cm_1]")
        except Exception:
            pass
    return vdat


def _ir_via_chemparseplot(path):
    try:
        from chemparseplot.parse.orca.freq import parse_orca_ir_spectrum
    except ImportError:
        return None
    modes = parse_orca_ir_spectrum(path, backend="text")
    if not modes:
        return None
    import pandas as pd
    vdat = pd.DataFrame(
        [
            {
                "Mode": m.mode,
                "freq": m.freq_cm1,
                "T2": m.intensity_km_mol,
                "TX": m.dipole[0],
                "TY": m.dipole[1],
                "TZ": m.dipole[2],
            }
            for m in modes
        ]
    )
    try:
        vdat["freq"] = vdat["freq"].astype("pint[cm_1]")
        vdat["T2"] = vdat["T2"].astype("pint[km/mol]")
    except Exception:
        pass
    return vdat


def _pop_via_chemparseplot(path, poptype):
    try:
        from chemparseplot.parse.orca.populations import parse_orca_populations
    except ImportError:
        return None
    try:
        rows = parse_orca_populations(path, kind=poptype)
    except (ValueError, TypeError):
        return None
    import pandas as pd
    data = []
    for r in rows:
        d = {"anum": r.atom_index, "atype": r.symbol, "pcharge": r.charge}
        if r.spin is not None:
            d["pspin"] = r.spin
        data.append(d)
    if not data:
        return None
    popdat = pd.DataFrame(data)
    popdat["population"] = poptype
    return popdat


class _OrcaRun:
    """Per-output adapter for multi-job experiment tables (``orcaExp``).

    Not a public parse API. Prefer chemparseplot for single-file energies,
    geomscan, IR, VPT2, and populations. This class stitches chemparseplot
    results (with legacy regex fallback for MDCI tables) into the dataframes
    ``orcaExp`` assembles across a harness tree.
    """

    def __init__(self, ofile):
        """Args:
            ofile: Path to one ORCA ``.out`` file.
        """
        self.eeval = None
        self.ofile = ofile
        self.runinfo = getRunInfo(self.ofile.parent)
        self.fin_sp_e = None
        self.get_evals(self.ofile)
        self.get_final_e()

    def __repr__(self):
        return f"{self.ofile}"

    def get_evals(self, ofile):
        with open(self.ofile) as of:
            flines = of.readlines()
            for line in flines:
                if OUT_REGEX["energy_evals"].search(line):
                    self.eeval = int(line.split()[3])
        return

    def get_final_e(self, dat=False):
        text = Path(self.ofile).read_text(encoding="utf-8", errors="replace")
        try:
            self.fin_sp_e = _resolved_final_energy(text) * ureg.hartree
        except ValueError as exc:
            raise ValueError(f"{exc} for {self.ofile}") from exc

    def final_sp_e(self):
        erow = self.runinfo
        erow["final_sp_energy"] = self.fin_sp_e.m
        erow["unit"] = self.fin_sp_e.u
        return erow

    def mult_energy_surface(
        self,
        etype=["Actual Energy", "MDCI", "MDCI w/o Triples", "SCF Energy"],
        npoints=None,
    ):
        """Multiple Energy surface dataframe generator

        This is a helper function to obtain a dataframe which contains multiple
        energy surfaces. The implementation leverages the `reduce` function from
        `functools` to merge a list of dataframes generated from the
        `single_energy_surface` calls.

        Args:
            etype (str,optional): The type of calculated energy surface to
                return. Defaults to `["Actual Energy", "MDCI", "MDCI w/o Triples",
                "SCF Energy"]` but can be any valid subset of the same.
            npoints (int,optional): The number of points over which a scan has
                taken place. Defaults to the number of evaluations calculated in
                the output file.

        Returns:
            pd.DataFrame: Returns a data frame of bond_length and energies

        .. _MDCI:
            https://www.its.hku.hk/services/research/hpc/software/orca

        """
        if isinstance(etype, str) or len(etype) == 1:
            if isinstance(etype, list):
                etype = etype[0]
            single = self.single_energy_surface(
                etype=etype
            )  #: Short circuit if single type is requested
            for key in self.runinfo.keys():
                single[key] = self.runinfo[key]
            return single
        elist = []
        for et in etype:
            runsurf = self.single_energy_surface(etype=et)
            elist.append(runsurf)
        eDat_all = reduce(lambda df1, df2: pd.merge(df1, df2, on="bond_length"), elist)
        for key in self.runinfo.keys():
            eDat_all[key] = self.runinfo[key]
        return eDat_all

    def single_energy_surface(self, etype="Actual Energy", npoints=None):
        """Single energy surface dataframe generator.

        Prefer chemparseplot.api.extract_orca_geomscan_energy when the
        Calculated Surface block is present; fall back to legacy regex tables
        for MDCI variants that still need the older line-oriented path.

        Args:
            etype (str,optional): Surface type label.
            npoints (int,optional): Expected scan length. When set, must match
                the number of points found or ``ValueError`` is raised (same
                contract as pre-suite callers / tests).

        Returns:
            pd.DataFrame: bond_length + energy column named *etype*
        """
        # Suite path: chemparseplot owns geomscan parse (bohr / hartree).
        try:
            from chemparseplot.api import extract_orca_geomscan_energy

            text = Path(self.ofile).read_text()
            dist, energy = extract_orca_geomscan_energy(text, energy_type=etype)
            n = len(getattr(dist, "magnitude", dist))
            if n > 0:
                if npoints is not None and n != npoints:
                    raise ValueError(
                        f"requested npoints={npoints} but {etype} surface has {n}"
                    )
                if hasattr(dist, "m_as"):
                    xvals = np.asarray(dist.m_as("bohr"), dtype=float)
                    yvals = np.asarray(energy.m_as("hartree"), dtype=float)
                else:
                    xvals = np.asarray(dist.magnitude, dtype=float)
                    yvals = np.asarray(energy.magnitude, dtype=float)
                if not (
                    np.isfinite(xvals).all() and np.isfinite(yvals).all()
                ):
                    raise ValueError(f"{etype} surface has a non-finite value")
                edat = pd.DataFrame({"bond_length": xvals, etype: yvals})
                if not edat.empty:
                    return edat
        except ValueError:
            raise
        except Exception:
            pass

        if etype not in OUT_REGEX:
            raise (NotImplementedError(f"{etype} has not been implemented yet"))
        if npoints is None:
            if self.eeval is None:
                raise ValueError(
                    f"{etype} surface not found for {self.runinfo['theory']}"
                )
            npoints = self.eeval
        xaxis = []
        yaxis = []
        sregexp = OUT_REGEX[etype]
        with open(self.ofile) as of:
            flines = of.readlines()
            for lnum, line in enumerate(flines):
                if sregexp.search(line):
                    offset = lnum + 1
                    for i in range(npoints):
                        try:
                            x, y = flines[offset + i].split()
                        except (IndexError, ValueError) as exc:
                            raise ValueError(
                                f"requested npoints={npoints} past end of "
                                f"{etype} surface"
                            ) from exc
                        xaxis.append(x)
                        yaxis.append(y)
        edat = pd.DataFrame(
            data=zip(xaxis, yaxis), columns=["bond_length", etype], dtype="float64"
        )
        if not edat.empty and not np.isfinite(edat.to_numpy(dtype=float)).all():
            raise ValueError(f"{etype} surface has a non-finite value")
        if edat.empty:
            raise (
                ValueError(f"{etype} surface not found for {self.runinfo['theory']}")
            )
        return edat

    def vib_freq(self):
        """Get the vibrational frequencies, and fails if there are more than one
        imaginary frequency"""
        suite = _vib_via_chemparseplot(self.ofile)
        if suite is not None and not suite.empty:
            return suite
        sregexp = OUT_REGEX["Vibrational Frequency"]
        vline = namedtuple("vline", "Mode freq imaginary")
        accumulate = []
        with open(self.ofile) as of:
            flines = of.readlines()
            for lnum, line in enumerate(flines):
                if sregexp.search(line):
                    idx = lnum + 1
                    while idx < len(flines):
                        stripped = flines[idx].strip()
                        if (
                            not stripped
                            or set(stripped) == {"-"}
                            or stripped.startswith("Scaling factor for frequencies")
                        ):
                            idx += 1
                            continue
                        break
                    if idx >= len(flines):
                        raise ValueError(
                            "truncated vibrational frequency block for "
                            f"{self.runinfo['theory']}"
                        )
                    while True:
                        if idx >= len(flines):
                            raise ValueError(
                                "truncated vibrational frequency block for "
                                f"{self.runinfo['theory']}"
                            )
                        if flines[idx].strip() == "":
                            break
                        raw = flines[idx].split()
                        if len(raw) == 3:
                            imag = False
                            freq = _finite_float(raw[1], "vibrational frequency")
                        elif len(raw) == 5:
                            imag = True
                            freq = _finite_float(raw[1], "vibrational frequency")
                        else:
                            raise ValueError(
                                "malformed vibrational frequency line: "
                                f"{flines[idx]!r}"
                            )
                        accumulate.append(
                            vline(
                                Mode=int(raw[0].replace(":", "")),
                                freq=freq,
                                imaginary=imag,
                            )
                        )
                        idx += 1
        vdat = pd.DataFrame(accumulate)
        vdat["freq"] = vdat["freq"].astype("pint[cm_1]")
        # TODO: Add experiment layer
        # TODO: Error if more than one imaginary
        # Check if greater 100 then it is not numerical
        # if vdat.empty:
        #     raise (
        #         ValueError(
        #             f"Spectra not found for {self.runinfo['theory']}, did you run FREQ?"
        #         )
        #     )
        # elif vdat.imaginary.value_counts()[1] > 1:
        #     warnings.warn(
        #         f"More than one imaginary mode, you did not find a saddle point",
        #         UserWarning,
        #     )
        # elif vdat.imaginary.value_counts()[1] == 0:
        #     raise (
        #         ValueError(
        #             "No imaginary frequencies found, check the geometry of reactant and product configurations"
        #         )
        #     )
        return vdat

    def vpt2_transitions(self):
        """Grabs the fundamental transition analysis from a VPT2 calculation"""
        suite = _vpt2_via_chemparseplot(self.ofile)
        if suite is not None and not suite.empty:
            for key in self.runinfo.keys():
                suite[key] = self.runinfo[key]
            return suite
        sregexp = OUT_REGEX["vpt2trans"]
        vline = namedtuple("vline", "Mode harmonic_freq vpt2_freq freq_diff")
        accumulate = []
        with open(self.ofile) as of:
            flines = of.readlines()
            for lnum, line in enumerate(flines):
                if sregexp.search(line):
                    offset = lnum + 4
                    i = 0
                    while True:
                        if offset + i >= len(flines):
                            raise ValueError(
                                "truncated VPT2 block for "
                                f"{self.runinfo['theory']}"
                            )
                        if "---" in flines[offset + i]:
                            break
                        raw = flines[offset + i].split()
                        if len(raw) < 4:
                            raise ValueError(
                                f"malformed VPT2 line: {flines[offset + i]!r}"
                            )
                        v = vline(
                            Mode=int(raw[0]),
                            harmonic_freq=_finite_float(raw[1], "VPT2 frequency"),
                            vpt2_freq=_finite_float(raw[2], "VPT2 frequency"),
                            freq_diff=_finite_float(raw[3], "VPT2 frequency"),
                        )
                        accumulate.append(v)
                        i = i + 1
        vdat = pd.DataFrame(accumulate)
        if vdat.empty:
            raise ValueError(
                f"Data not found for {self.runinfo['theory']}, did you run VPT2?"
            )
        vdat["harmonic_freq"] = vdat["harmonic_freq"].astype("pint[cm_1]")
        vdat["vpt2_freq"] = vdat["vpt2_freq"].astype("pint[cm_1]")
        vdat["freq_diff"] = vdat["freq_diff"].astype("pint[cm_1]")
        if vdat.empty:
            raise (
                ValueError(
                    f"Data not found for {self.runinfo['theory']}, did you run VPT2?"
                )
            )
        else:
            for key in self.runinfo.keys():
                vdat[key] = self.runinfo[key]
        return vdat

    def ir_spec(self):
        """Grabs the non-ZPE corrected IR Spectra and the dipole derivatives for
        intensities"""
        suite = _ir_via_chemparseplot(self.ofile)
        if suite is not None and not suite.empty:
            for key in self.runinfo.keys():
                suite[key] = self.runinfo[key]
            return suite
        sregexp = OUT_REGEX["irSpectrum"]
        vline = namedtuple("vline", "Mode freq T2 TX TY TZ")
        accumulate = []
        with open(self.ofile) as of:
            flines = of.readlines()
            for lnum, line in enumerate(flines):
                if sregexp.search(line):
                    offset = lnum + 5
                    i = 0
                    while True:
                        if offset + i >= len(flines):
                            raise ValueError(
                                "truncated IR block for "
                                f"{self.runinfo['theory']}"
                            )
                        if flines[offset + i] == "\n":
                            break
                        raw = flines[offset + i].split()
                        raw = [tok for tok in raw if tok not in {":", "(", ")"}]
                        if len(raw) < 6:
                            raise ValueError(
                                f"malformed IR line: {flines[offset + i]!r}"
                            )
                        v = vline(
                            Mode=int(raw[0].replace(":", "")),
                            freq=_finite_float(raw[1], "IR frequency"),
                            T2=_finite_float(raw[2], "IR intensity"),
                            TX=_finite_float(raw[3].replace("(", ""), "IR dipole"),
                            TY=_finite_float(raw[4], "IR dipole"),
                            TZ=_finite_float(raw[5].replace(")", ""), "IR dipole"),
                        )
                        accumulate.append(v)
                        i = i + 1
        vdat = pd.DataFrame(accumulate)
        if vdat.empty:
            raise ValueError(
                f"Spectra not found for {self.runinfo['theory']}, did you run FREQ?"
            )
        vdat["T2"] = vdat["T2"].astype("pint[km/mol]")
        vdat["freq"] = vdat["freq"].astype("pint[cm_1]")
        if vdat.empty:
            raise (
                ValueError(
                    f"Spectra not found for {self.runinfo['theory']}, did you run FREQ?"
                )
            )
        else:
            for key in self.runinfo.keys():
                vdat[key] = self.runinfo[key]
        return vdat

    def single_population_analysis(self, poptype="Mulliken", /):
        """Single population analysis dataframe generator

        Args:
            poptype (str,optional): The type of population analysis to
            return. Defaults to 'Mulliken'.

        Returns:
            pd.DataFrame: Returns a data frame of the population analysis

        """
        if poptype not in OUT_REGEX:
            raise (NotImplementedError(f"{poptype} has not been implemented yet"))
        text = Path(self.ofile).read_text(encoding="utf-8", errors="replace")
        n_headers = len(OUT_REGEX[poptype].findall(text))
        suite = _pop_via_chemparseplot(self.ofile, poptype)
        if (
            suite is not None
            and not suite.empty
            and n_headers <= 1
            and {"anum", "atype", "pcharge"}.issubset(suite.columns)
        ):
            return _align_population_frame(suite, poptype)
        sregexp = OUT_REGEX[poptype]
        chargeline = namedtuple("chargeline", "anum atype pcharge")
        fulline = namedtuple("fulline", "anum atype pcharge pspin")
        accumulate = []
        flines = text.splitlines(keepends=True)
        for lnum, line in enumerate(flines):
            if not sregexp.search(line):
                continue
            offset = lnum + 2
            i = 0
            while True:
                if offset + i >= len(flines):
                    raise ValueError(
                        f"truncated {poptype} block for {self.runinfo['theory']}"
                    )
                current = flines[offset + i]
                if "Sum" in current:
                    break
                if offset + i + 1 >= len(flines):
                    raise ValueError(
                        f"truncated {poptype} block for {self.runinfo['theory']}"
                    )
                if "--" in flines[offset + i + 1]:
                    break
                raw = current.split()
                if len(raw) < 3:
                    raise ValueError(f"malformed {poptype} line: {current!r}")
                if "SPIN" in line:
                    c = fulline(
                        anum=raw[0],
                        atype=raw[1],
                        pcharge=_finite_float(raw[-2], f"{poptype} charge"),
                        pspin=_finite_float(raw[-1], f"{poptype} spin"),
                    )
                else:
                    c = chargeline(
                        anum=raw[0],
                        atype=raw[1],
                        pcharge=_finite_float(raw[-1], f"{poptype} charge"),
                    )
                accumulate.append(c)
                i = i + 1
        if not accumulate:
            raise ValueError(f"{poptype} not found for {self.runinfo['theory']}")
        popdat = pd.DataFrame(accumulate)
        step = popdat.anum.count() / popdat.anum.nunique()
        popdat["step"] = np.asarray(
            np.repeat(np.arange(1, step + 1), popdat.anum.nunique()), dtype=int
        )
        popdat["population"] = poptype
        if popdat.empty:
            raise (ValueError(f"{poptype} not found for {self.runinfo['theory']}"))
        return popdat

    def mult_population_analysis(self, poptype=["Mulliken", "Loewdin"], /):
        """Multiple population analysis dataframe generator

        This is a helper function to obtain a dataframe which contains multiple
        population analysis outputs. The implementation is similar to the energy surface helper.

        Args:
            poptype (str,optional): The type of calculated energy surface to
                return.

        Returns:
            pd.DataFrame: Returns a data frame of population analysis types
        """
        if isinstance(poptype, str) or len(poptype) == 1:
            if isinstance(poptype, list):
                poptype = poptype[0]
            single = self.single_population_analysis(poptype)
            for key in self.runinfo.keys():
                single[key] = self.runinfo[key]
            return single
        poplist = []
        for pt in poptype:
            runsurf = self.single_population_analysis(pt)
            poplist.append(runsurf)
        popdat = reduce(lambda df1, df2: pd.concat([df1, df2]), poplist)
        for key in self.runinfo.keys():
            popdat[key] = self.runinfo[key]
        return popdat
