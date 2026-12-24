=======================
Contributing to Wailord
=======================


Report a problem
================

Include the Wailord and Python versions, the operating system, the smallest
input that reproduces the problem and the result you expected. For a reader
bug, include the ORCA version and the lines that identify the method, state,
geometry and reported quantity. Remove private paths and unpublished data
before posting a `report <https://github.com/HaoZeke/wailord/issues>`__.

Run the tests
=============

Use `uv <https://docs.astral.sh/uv/>`__ from a checkout. The test workflow
runs on Python 3.11 and 3.12. Use the same version for installation and
testing.

.. code:: bash

   uv sync --locked --python 3.12 --extra test --extra docs
   uv run --no-sync pytest -v

For a generator change, add a small XYZ file, calculation settings and
assertions on the generated inputs under ``tests/io/orca/inpgen``. Keep the
test independent of schedulers and external calculations. For a reader change,
compare a value and its units with the source output. The example in
``tests/io/orca/test_water_example.py`` reads two different charge states.

Edit the manual
===============

Edit the Org files under ``docs/orgmode``. The four package documents
``readme.org``, ``history.org``, ``contributing.org`` and ``authors.org``
export to the corresponding uppercase files at the repository root. Other
pages export to ``docs/``. Link between chapters with an Org file link. Sphinx
takes the example code from ``docs/examples/``.

.. code:: bash

   uv run --script docs/export.py
   uv run --script docs/export.py --check
   uv run --no-sync sphinx-build -b html -W --keep-going docs genDocs

Open ``genDocs/index.html``. Check both the links and the results in the
examples. Commit the Org files and their generated reStructuredText together.
The documentation job checks the exports before it builds the site. The
package metadata takes the long description from ``README.rst``.

Prepare a release
=================

Add the release heading and date in ``docs/orgmode/history.org`` and export
the package documents. Run ``scripts/set-version.sh X.Y.Z`` with the same
version and inspect the manifest and lockfile changes. The release workflow
checks the tag against both manifests before publishing to PyPI.
