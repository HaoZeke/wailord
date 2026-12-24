=============================
Read the energy of each state
=============================


A neutral water molecule and its dication can both have a singlet state. A
table indexed by spin alone loses that distinction. Read the charge and
multiplicity together, then check an energy against the original output.

Read the sample tree
====================

Follow the :doc:`checkout instructions <installation>`. The sample calculation
files are in ``tests/io/orca/test_spin/water`` in the repository. Run from its
top-level ``wailord`` directory.

.. code:: bash

   uv run --no-sync python docs/examples/read_water.py

.. literalinclude:: examples/read_water.py
   :language: python

The table contains 14 states. Among them are two singlets.

====== ======= ======================
Charge State   Final energy (hartree)
====== ======= ======================
0      singlet -75.585401368678
2      singlet -74.154407545280
====== ======= ======================

Open ``wailordFold/O1H2_water/UHF/spin_01/SP/3-21G/orca.out`` under the sample
directory. The last ``FINAL SINGLE POINT ENERGY`` line gives the first value.
Repeat with ``spin_21`` for the second. These outputs exercise the reader. The
energies refer to different electron counts.

Check a table from your own runs
================================

- Point ``root`` at a directory with completed outputs. The
  :doc:`hydrogen example <usage>` stops at input generation, so its files
  contain no energies.
- Keep the units attached until you select the unit for display. The ``deci``
  argument sets the number of decimal places in the table.
- Use ``full=True`` to keep the file paths and final coordinates. The geometry
  angle uses the first three atoms, so use a system with at least three atoms
  for this table.
- If the reader reports a state mismatch, compare the charge and multiplicity
  on the coordinate line with the folder name. Check the input before grouping
  results across runs.
