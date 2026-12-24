===============
Install Wailord
===============


Use Python 3.11 or newer. The :doc:`two-basis example <usage>` writes input
files, so you can check the installation before setting up ORCA or a
scheduler.

Install from PyPI
=================

On Linux or macOS, create an isolated environment and activate it.

.. code:: bash

   python3 -m venv .venv
   . .venv/bin/activate
   python -m pip install wailord
   python -c "from importlib.metadata import version; print(version('wailord'))"

On Windows, activate the environment with ``.venv\Scripts\Activate.ps1`` in
PowerShell. Use the same interpreter for installation and for the example. If
the import fails, compare ``python -m pip show wailord`` with
``python -c "import sys; print(sys.executable)"``.

Choose optional tools
=====================

- ``python -m pip install 'wailord[grammar]'`` adds the grammar readers.
- ``python -m pip install 'wailord[pychum]'`` adds single-input generation.
- ``python -m pip install 'wailord[suite]'`` installs both sets of tools.

Install the checkout
====================

To read the sample outputs or run the tests, install
`uv <https://docs.astral.sh/uv/>`__ and use the locked dependencies.

.. code:: bash

   git clone https://github.com/HaoZeke/wailord.git
   cd wailord
   uv sync --locked --extra test --extra docs
   uv run --no-sync pytest -v
   uv run --script docs/export.py --check
   uv run --no-sync sphinx-build -b html -W --keep-going docs genDocs

Start at ``genDocs/index.html`` to read the local manual.
