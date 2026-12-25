# Contributing to Wailord

## Report a problem

Include the Wailord and Python versions, the operating system, the smallest input that reproduces the problem and the result you expected.
For a reader bug, include the ORCA version and the lines that identify the method, state, geometry and reported quantity.
Remove private paths and unpublished data before posting a [report](https://github.com/HaoZeke/wailord/issues).
Report a security problem as [SECURITY.md](SECURITY.md) describes, not in a public issue.

## Run the tests

Install [uv](https://docs.astral.sh/uv/).
The test workflow runs on Python 3.11 and 3.12.

```bash
uv sync --locked --python 3.12 --extra test
uv run --no-sync pytest -v
```

For a generator change, add a small XYZ file, calculation settings and assertions on the generated inputs under `tests/io/orca/inpgen`.
Keep the test independent of schedulers and external calculations.
For a reader change, compare a value and its units with the source output.
The example in `tests/io/orca/test_water_example.py` reads two different charge states.

## Edit the manual

The pages are Org files in `docs/orgmode`, and they show the programs of `docs/examples`.
This command builds them into `docs/build`:

```bash
pixi run -e docs docbld
```

## Send a change

The [guide that all sister projects share](https://github.com/stackhands/.github/blob/main/CONTRIBUTING.md) describes branches, commit messages and the checks of a pull request.
Add a line for your change to the section "Unreleased" of [CHANGELOG.md](CHANGELOG.md).

A maintainer releases as the [release guide](https://github.com/stackhands/.github/blob/main/RELEASING.md) describes.
