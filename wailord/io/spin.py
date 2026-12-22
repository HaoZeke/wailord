# -*- coding: utf-8 -*-
"""Charge and multiplicity of a run.

ORCA reads both from the coordinate line: ``*xyz 1 2`` is a doublet cation. An
experiment tree names the pair in a directory without a space, ``spin_12``. A
name with more than two digits can have two readings: ``spin_112`` is charge 1
with multiplicity 12, or charge 11 with multiplicity 2.
"""

import re

_NAMES = (
    "singlet",
    "doublet",
    "triplet",
    "quartet",
    "quintet",
    "sextet",
    "septet",
    "octet",
    "nonet",
)

_CONFIGURED_RE = re.compile(r"\s*([+-]?\d+)\s+(\d+)\s*")


def multiplicity_name(mult):
    """Name of the multiplicity ``mult`` = 2S + 1 (``13-plet`` above a nonet)."""
    if mult < 1:
        raise ValueError(f"multiplicity must be positive, got {mult}")
    return _NAMES[mult - 1] if mult <= len(_NAMES) else f"{mult}-plet"


def directory_name(charge, mult):
    """Directory of a spin state in an experiment tree."""
    return f"spin_{charge}{mult}"


def directory_states(name):
    """Every (charge, multiplicity) whose directory is ``name``."""
    pair = name.removeprefix("spin_")
    states = []
    for cut in range(1, len(pair)):
        try:
            state = int(pair[:cut]), int(pair[cut:])
        except ValueError:
            continue
        # Going back to the name drops the readings with a leading zero.
        if state[1] > 0 and directory_name(*state) == name:
            states.append(state)
    return states


def configured_state(text):
    """(charge, multiplicity) of a configured spin such as ``"-1 2"``.

    The spelling of the directories (``"01"``) works while it has one reading.
    """
    pair = _CONFIGURED_RE.fullmatch(str(text))
    if pair:
        states = [(int(pair[1]), int(pair[2]))]
    else:
        states = directory_states(f"spin_{text}")
    if len(states) != 1 or states[0][1] < 1:
        raise ValueError(f"spin must be 'charge multiplicity', got {text!r}")
    return states[0]
