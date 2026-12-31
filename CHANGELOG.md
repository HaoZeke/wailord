# Changelog

This file records notable changes to Wailord, and `HISTORY.rst` publishes the
detailed release history generated from `docs/orgmode/history.org`.

## [Unreleased]

- Read final energies, the atom count and Cartesian coordinates through
  chemparseplot.
  The last atom count is kept.
  An unreadable coordinate block raises `ValueError`.
  A block whose atom count differs also raises `ValueError`.
  A dummy label `-` and an embedding label such as `Mg>` are read once
  chemparseplot supports them and are refused with an error before that.
- Normalize the homepage canonical and `og:url` links to `https://wailord.xyz/`.
- Read the two singlet energies in the water example and verify the charge.
- Keep the manual and package documents in Org and verify their exports.
- Keep basis names such as `def2-SVP` intact in generated input files and apply
  the configured charge and multiplicity when a folder stays ambiguous.
- Check the two-basis example in the manual against generated files without an
  external quantum chemistry binary or a scheduler.

## [0.3.0] - 2026-12-23

- Read runs of every charge and multiplicity via `genEBASet`, adding a `charge`
  column to result tables.
- Write configured charge and multiplicity cleanly to input files and reject
  ambiguous state folders.
- Delegate energy surfaces, vibrations, infrared spectra, vibrational
  perturbation transitions, and populations to `chemparseplot>=1.16.0`.
- Reject malformed `.xyz` rows, truncated calculation outputs, non-positive
  temperatures, and unsafe experiment configuration paths.

## [0.2.0] - 2026-07-19

- Completed suite migration: removed `xyzIO` and legacy shims in favor of
  `chemparseplot`, `pychum`, and the `orcaExp`/`inpGenerator` batch surface.

## [0.1.5] - 2026-07-19

- Raised suite minimums to `chemparseplot>=1.9.17`, `rgpycrumbs>=1.10.10`, and
  Python `>=3.11`; documented `wailord[suite]`.

## [0.1.4] - 2026-07-18

- Delegated `.xyz` and energy parsing to `chemparseplot` and aligned
  `GPL-3.0-only` packaging metadata.

## [0.1.3] - 2026-07-09

- Cleaned Hatch sdist exclusions and configured PyPI token publishing.

## [0.1.2] - 2026-07-09

- Pinned `pandas>=2.2` wheels and moved `siuba` to test extras.

## [0.1.1] - 2026-07-09

- Raised Python floor to `>=3.10` for suite dependencies.

## [0.1.0] - 2023-11-15

- Rewrote the library with reduced runtime dependencies.

## [0.0.2] - 2020-12-27

- Added second-order vibrational perturbation calculations and bug fixes.

## [0.0.1] - 2020-12-15

- Initial PyPI release with infrared spectra, energy surfaces, multi-run input
  generators, and Netlify documentation.
