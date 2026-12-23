# Energy surfaces

ORCA prints its surfaces after a scan of geometry parameters (`%paras`) and after
a relaxed scan (`%geom`):

- `bond`: relaxed scan of the bond in hydrogen bromide. The energies fill their
  column.
- `dihedral`: relaxed scan of the torsion in hydrogen peroxide, with negative
  angles.
- `one_point`: parameter scan of the hydrogen molecule with a single point.
- `two_coordinates`: parameter scan of water over two coordinates.
- `autoci`: parameter scan of the hydrogen molecule with AUTOCI-CCSD.

`wailord` wrote each input from the `orca.yml` of its experiment, and ORCA 6.1.0
printed the outputs. Only the host name, the working directory and the path of
the program were removed.
