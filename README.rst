=======
Wailord
=======


.. image:: https://raw.githubusercontent.com/HaoZeke/wailord/main/docs/img/cover.jpeg
        :alt: Wailord cover

.. image:: https://img.shields.io/pypi/v/wailord.svg
        :target: https://pypi.org/project/wailord/

.. image:: https://zenodo.org/badge/303189277.svg
        :target: https://zenodo.org/badge/latestdoi/303189277
        :alt: Zenodo Status

.. image:: https://github.com/HaoZeke/wailord/actions/workflows/build_wailord.yml/badge.svg
        :target: https://github.com/HaoZeke/wailord/actions/workflows/build_wailord.yml
        :alt: Build Status

.. image:: https://api.netlify.com/api/v1/badges/2209e709-8d41-46ee-bf4d-0b116f9243b1/deploy-status
        :target: https://app.netlify.com/sites/wailord/deploys
        :alt: Documentation Status

Wailord writes `ORCA <https://orcaforum.kofo.mpg.de/>`__ inputs and job
scripts for a set of calculations. The `first
example <https://wailord.xyz/usage>`__ varies the basis set of a hydrogen
molecule and checks the charge, multiplicity and method in both files. It runs
without ORCA or a scheduler.

.. code:: bash

   python -m pip install wailord

Read the `installation guide <https://wailord.xyz/installation>`__ for
optional readers, `compare results for different
charges <https://wailord.xyz/results>`__ or look up a function in the `API
reference <https://wailord.xyz/source/wailord>`__.

Prepare and read a batch
========================

- Use ``wailord.io.inp.inpGenerator`` to combine XYZ files, a YAML matrix and
  a job template. Each calculation has its own input. Split-job syntax is
  unsupported.
- Check the generated scripts before submission. Running ``harness.sh`` calls
  ``qsub`` when available and falls back to Bash.
- Assemble results with ``wailord.io.orca.orcaExp``. Use ``genEBASet`` for
  energies and angles or ``calc_htst`` for rates.
- Use ``wailord.exp.cookies`` for an experiment template and
  ``wailord.io.xyz.coord_block`` to embed coordinates.

Choose a reader or a single input writer
========================================

`chemparseplot <https://chemparseplot.rgoswami.me/>`__ reads XYZ files, ORCA
energies, geometry scans, spectra and populations. Use
`pychum <https://pychum.rgoswami.me/>`__ to write an individual input with
``pychum.render_orca``. Wailord shares the ``rgpkgs`` configuration through
``rgpycrumbs``. See ``wailord.suite`` for the package settings.

.. code:: bash

   python -m pip install 'wailord[suite]'

The suite adds the grammar readers and single-input tools. For eOn CON and
outcome files use chemparseplot and
`readcon-core <https://github.com/lode-org/readcon-core>`__ (the
`readcon <https://pypi.org/project/readcon/>`__ package on PyPI).

Credits and license
===================

Wailord began during `EFN115F <https://notendur.hi.is/~hj/reikniefnafr/>`__
with the `Python package
template <https://github.com/audreyr/cookiecutter-pypackage>`__ for
`Cookiecutter <https://github.com/audreyr/cookiecutter>`__. The
`cover <https://wallhaven.cc/w/4xgw53>`__ comes from wallhaven and the
`favicon <https://archives.bulbagarden.net/wiki/File:321Wailord_AG_anime.png>`__
from Bulbagarden. Cite Wailord through
`Zenodo <https://zenodo.org/badge/latestdoi/303189277>`__. Wailord is
distributed under the GNU General Public License v3.
