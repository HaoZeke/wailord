# Wailord

[![PyPI](https://img.shields.io/pypi/v/wailord.svg)](https://pypi.org/project/wailord/)
[![Zenodo](https://zenodo.org/badge/303189277.svg)](https://zenodo.org/badge/latestdoi/303189277)
[![Build Status](https://github.com/HaoZeke/wailord/actions/workflows/build_wailord.yml/badge.svg)](https://github.com/HaoZeke/wailord/actions/workflows/build_wailord.yml)
[![Documentation Status](https://api.netlify.com/api/v1/badges/2209e709-8d41-46ee-bf4d-0b116f9243b1/deploy-status)](https://app.netlify.com/sites/wailord/deploys)

Wailord writes [`ORCA`](https://orcaforum.kofo.mpg.de/) quantum chemistry inputs
and job scripts for batches of calculations. The [first
example](https://wailord.xyz/usage) varies the basis set of a hydrogen molecule
and checks charge and multiplicity in both files without an external quantum
chemistry engine or a scheduler.

```bash
python -m pip install wailord
```

The [installation guide](https://wailord.xyz/installation) lists optional
readers for these calculations. The [results
guide](https://wailord.xyz/results) compares runs across charges, and the [API
reference](https://wailord.xyz/source/wailord) documents each module.

## Prepare and read a batch

- Use `wailord.io.inp.inpGenerator` to combine `.xyz` coordinate files, a YAML
  matrix, and a job template so each calculation gets its own input; split-job
  syntax remains unsupported.
- Check generated scripts before submission. Running `harness.sh` calls `qsub`
  when available and falls back to Bash.
- Assemble results with `wailord.io.orca.orcaExp`. Use `genEBASet` for energies
  and angles or `calc_htst` for rates.
- Use `wailord.exp.cookies` for an experiment template and
  `wailord.io.xyz.coord_block` to embed coordinates.

## Choose a reader or single-input writer

[chemparseplot](https://chemparseplot.rgoswami.me/) reads `.xyz` files, quantum
chemistry energies, geometry scans, and vibrational spectra. Use
[pychum](https://pychum.rgoswami.me/) to write an individual input with
`pychum.render_orca`. Wailord shares the `rgpkgs` configuration through
`rgpycrumbs`; see `wailord.suite` for package settings.

```bash
python -m pip install 'wailord[suite]'
```

The suite extra installs the grammar readers and single-input tools alongside
those readers. For `eOn` `.con` and outcome files use `chemparseplot` and
[readcon-core](https://github.com/lode-org/readcon-core).

## Credits and license

Wailord began during [EFN115F](https://notendur.hi.is/~hj/reikniefnafr/) with
the [Python package template](https://github.com/audreyr/cookiecutter-pypackage)
for [Cookiecutter](https://github.com/audreyr/cookiecutter). Cite Wailord
through [Zenodo](https://zenodo.org/badge/latestdoi/303189277). Wailord uses the
`GPL-3.0-only` license (`LICENSE`).
