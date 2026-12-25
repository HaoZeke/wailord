# Changelog

## Unreleased

- Read the two singlet energies in the water example and check the charge.
- Keep the manual in Org, and the README, this list and the contributor guide in
  Markdown.
- Keep basis names such as `def2-SVP` intact in ORCA input files and use
  the configured charge and multiplicity when a folder is ambiguous.
- Keep basis and method names in result tables when a calculation uses
  a label outside the preferred sort order.
- Check the two-basis example in the manual against the generated files.
  The example needs neither ORCA nor a batch scheduler.

## [0.3.0](https://github.com/HaoZeke/wailord/releases/tag/v0.3.0) - 2026-12-23

- Read runs of every charge and multiplicity. `genEBASet` raised
  `NotImplementedError` for every folder but `spin_01` and `spin_03`. The state
  comes from the coordinate line that ORCA repeats in its output, the folder has to
  name the same state, and the tables have a new column `charge`.
- Write the configured charge and multiplicity to the inputs. The spin `"-1 2"`
  became `*xyz - 1 2` and `"1 10"` became `*xyz 1 1 0`. Two states that share a
  folder, such as `"1 12"` and `"11 2"`, are refused.
- Read energy surfaces with chemparseplot only. The expressions that stood in for it
  are gone: they were needed because the library was asked for `SCF Energy` instead
  of the `SCF energy` that ORCA prints. Relaxed scans and the surfaces of MP2,
  AUTOCI and MRCC can be read, always in the units of the output.
- Raise `ValueError` for a surface that is cut off, printed twice, or a function of
  two coordinates, and for one without the requested `npoints`, which
  `mult_energy_surface` ignored.
- Read vibrations, IR spectra, VPT2 transitions and populations with chemparseplot
  only, and drop the second reader for each. `orcaExp.get_vib_freq` works: it raised
  `KeyError` for every experiment. A run without frequencies raises `ValueError`.
  In the population tables `anum` always holds integers and no element ends in a
  colon (`Br:`).
- Require chemparseplot\>=1.16.0, the first version that reads a surface of one point.
- Refuse names in an experiment configuration that hold a slash or a shell character,
  and do not write through symbolic links. The experiment template reads its values
  as data; its hook used to run whatever the project name contained.
- Raise `ValueError` for an XYZ row that is not a symbol and three finite numbers,
  for an output whose coordinates, basis set or final energy is missing, cut off or not
  finite, and in `calc_htst` for a temperature that is not positive or a run without
  positive frequencies.

## [0.2.0](https://github.com/HaoZeke/wailord/releases/tag/v0.2.0) - 2026-07-19

- Finish suite migration (no more deprecation shims):

  - `xyzIO` removed - use `chemparseplot.api.parse_xyz` /
    `wailord.io.xyz.parse_xyz`; harness helpers `coord_block` /
    `atom_symbols` / `rewrite_xyz`.
  - `parseOut` / `orcaVis` are private (`_parse_out` / `_OrcaRun`);
    public multi-job surface is `orcaExp` + `calc_htst` / `genEBASet`.
  - `inpGenerator` stays as the multi-job YAML harness (batch shell);
    single-run ORCA inputs remain `pychum.render_orca`.

- Drop local XYZ grammar; chemparseplot grammar track owns structured XYZ.

## [0.1.5](https://github.com/HaoZeke/wailord/releases/tag/v0.1.5) - 2026-07-19

- Raise suite floors to chemparseplot\>=1.9.17 and rgpycrumbs\>=1.10.10.
- requires-python \>=3.11 (matches chemparseplot 1.9.17).
- Restore legacy `xyzdat.coord_block` / `atom_types` shape when XYZ is
  parsed via chemparseplot so deprecated `inpGenerator` still works.
- Document `wailord[suite]` as the recommended one-shot install for suite peers.
- Inventory: keep HTST, cookiecutter templates, and SLURM out filters in the
  batch shell; siuba remains absent (not ported).

## [0.1.4](https://github.com/HaoZeke/wailord/releases/tag/v0.1.4) - 2026-07-18

- Slim proxy: XYZ and final-energy paths prefer chemparseplot grammar track.
- Proxy vib/IR/VPT2/populations and geomscan through chemparseplot when present.
- Deprecate `inpGenerator` in favor of pychum; document migration in README.
- Drop `vg`; bond lengths/angles use NumPy only (conda-forge friendly metadata).
- Align package license metadata with `LICENSE` (GPL-3.0-only).
- Runtime `install_requires` are library deps only (no Sphinx/black/flake8).
- Keep exp/cookies and suite bridge as the batch-shell surface.

## [0.1.3](https://github.com/HaoZeke/wailord/releases/tag/v0.1.3) - 2026-07-09

- Clean packaging: hatch include/exclude so sdist is package-only (no local venvs).
- Release workflow: PyPI token auth (OIDC publisher not configured) + valid gh release create.

## [0.1.2](https://github.com/HaoZeke/wailord/releases/tag/v0.1.2) - 2026-07-09

- Fix CI: pin pandas\>=2.2 wheels; move siuba to test extra (old pandas sdist fails on modern Python).
- requires-python \>=3.10 for rgpkgs suite deps.
- Yanked on PyPI: contaminated sdist.

## [0.1.1](https://github.com/HaoZeke/wailord/releases/tag/v0.1.1) - 2026-07-09

- requires-python \>=3.10 (suite deps).
- chemparseplot\>=1.9.8, rgpycrumbs\>=1.9.18.

## [0.1.0](https://github.com/HaoZeke/wailord/releases/tag/v0.1.0) - 2023-11-15

- Rewritten from scratch
- Less dependencies

## [0.0.2](https://github.com/HaoZeke/wailord/releases/tag/v0.0.2) - 2020-12-27

- Bugfix release
- Added VPT2 calculations

## [0.0.1](https://github.com/HaoZeke/wailord/releases/tag/v0.0.1) - 2020-12-15

- First release on PyPI
- IR Spectra
- Energy surfaces (geometry / param)
- Single point calculations
- Multi-run input generators
- Generic syntax helpers for block and keyword inputs
- Zenodo DOI
- Netlify Docs
