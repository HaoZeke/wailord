# Wailord

Writes the inputs and job scripts of a set of [ORCA](https://orcaforum.kofo.mpg.de/) calculations, and reads their results into tables.

[![docs](https://github.com/HaoZeke/wailord/actions/workflows/docs.yml/badge.svg)](https://wailord.xyz)
[![PyPI](https://img.shields.io/pypi/v/wailord)](https://pypi.org/project/wailord/)
[![DOI](https://zenodo.org/badge/303189277.svg)](https://zenodo.org/badge/latestdoi/303189277)

![Wailord cover](https://raw.githubusercontent.com/HaoZeke/wailord/main/docs/img/cover.jpeg)

## Quick start

```bash
python -m pip install wailord
```

The [first example](https://wailord.xyz/usage.html) varies the basis set of a hydrogen molecule, and checks the charge, multiplicity and method in both files.
It runs without ORCA or a scheduler.

The [installation guide](https://wailord.xyz/installation.html) names the optional readers.
[Compare results for different charges](https://wailord.xyz/results.html), or look up a function in the [API reference](https://wailord.xyz/source/wailord.html).

## Prepare and read a batch

- `wailord.io.inp.inpGenerator` combines XYZ files, a YAML matrix and a job template.
  Each calculation has its own input.
  Split-job syntax is unsupported.
- Check the generated scripts before submission.
  Running `harness.sh` calls `qsub` when available and falls back to Bash.
- `wailord.io.orca.orcaExp` assembles the results.
  `genEBASet` gives energies and angles, and `calc_htst` rates.
- `wailord.exp.cookies` holds an experiment template, and `wailord.io.xyz.coord_block` embeds coordinates.

## Choose a reader or a single input writer

[chemparseplot](https://chemparseplot.rgoswami.me/) reads XYZ files, ORCA energies, geometry scans, spectra and populations.
[pychum](https://pychum.rgoswami.me/) writes an individual input with `pychum.render_orca`.
Wailord shares the `rgpkgs` configuration through `rgpycrumbs`.
`wailord.suite` has the package settings.

```bash
python -m pip install 'wailord[suite]'
```

The suite adds the grammar readers and single-input tools.
For eOn CON and outcome files use chemparseplot and [readcon-core](https://github.com/lode-org/readcon-core), the [readcon](https://pypi.org/project/readcon/) package on PyPI.

## Layout

| Folder | What it holds |
|---|---|
| `wailord` | The package |
| `docs/orgmode` | The manual |
| `docs/examples` | The programs that the manual shows and the tests run |
| `tests` | Tests, with sample outputs of ORCA |

## Development

```bash
uv sync --locked --extra test
uv run --no-sync pytest
```

[CONTRIBUTING.md](CONTRIBUTING.md) says more.
A maintainer releases as the [shared guide](https://github.com/stackhands/.github/blob/main/RELEASING.md) describes, and [CHANGELOG.md](CHANGELOG.md) lists the changes.

## Credits and license

Wailord began during [EFN115F](https://notendur.hi.is/~hj/reikniefnafr/) with the [Python package template](https://github.com/audreyr/cookiecutter-pypackage) for [Cookiecutter](https://github.com/audreyr/cookiecutter).
Many people have [worked on it](https://github.com/HaoZeke/wailord/graphs/contributors).
The [cover](https://wallhaven.cc/w/4xgw53) comes from wallhaven and the [favicon](https://archives.bulbagarden.net/wiki/File:321Wailord_AG_anime.png) from Bulbagarden.
Cite Wailord through [Zenodo](https://zenodo.org/badge/latestdoi/303189277) or with [CITATION.cff](CITATION.cff).

Wailord is distributed under the GNU General Public License v3.
