========================
Generate two ORCA inputs
========================


How does changing the basis set affect the energy of a hydrogen molecule? Keep
the geometry, method, charge and multiplicity fixed and prepare one
single-point calculation for each basis. You only need
:doc:`Wailord <installation>` to prepare the files. The example runs no
calculation and submits no job.

Build the directory tree
========================

In an empty directory, save the following example as
:download:`two_bases.py <examples/two_bases.py>` and run
``python two_bases.py``. It writes the geometry, a job template and a YAML
configuration in the current directory. Use a fresh directory each time
because the script writes those files on every run.

.. literalinclude:: examples/two_bases.py
   :language: python

Check the result
================

You should see two paths. The last part of each line is the first line of the
corresponding ORCA input.

::

   wailordFold/H2_h2/RHF/spin_01/SP/3-21G/orca.inp !RHF 3-21G SP
   wailordFold/H2_h2/RHF/spin_01/SP/6-31G/orca.inp !RHF 6-31G SP

The ``*xyz 0 1`` line gives the total charge and multiplicity. Both inputs
describe neutral hydrogen in a singlet state. Inspect the two coordinate
blocks before using your own job template.

The template here contains a comment only. For a calculation, put the ORCA
command appropriate to your installation in ``basejob.sh`` and generate the
tree again. Inspect ``harness.sh`` first. Running it submits the job scripts
with ``qsub`` when available and executes them with Bash otherwise.

Change one thing at a time
==========================

- **More geometries.** Point ``xyz`` at a directory of XYZ files. Run from the
  directory containing the YAML file and give each geometry a unique filename.
  Two geometries and two bases produce four inputs.
- **Different spin states.** Write each pair as a quoted string such as
  ``"1 2"`` for a doublet cation. Two states can share a folder name, for
  example ``"1 12"`` and ``"11 2"``. Wailord rejects that pair. Split the
  states across experiments.
- **Missing scripts.** Check that ``jobscript`` names a file beside the YAML
  file. Wailord copies that template into each calculation directory.

Use `pychum <https://pychum.rgoswami.me/>`__ for an individual input. For
completed runs, `chemparseplot <https://chemparseplot.rgoswami.me/>`__
provides output readers and plots. The :doc:`water example <results>` shows
how Wailord joins the results for several states.
