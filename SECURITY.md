# Security Policy

## Reporting a vulnerability

Email the maintainer at [rgoswami@ieee.org](mailto:rgoswami@ieee.org) with a
description, a reproducer, the affected version, and the expected impact. Do
not open a public issue for security matters.

There is no bug bounty.

## Supported versions

Security fixes land on `main` and ship in the next release. Older releases
receive best-effort attention; upgrade to the latest one.

## Scope

In scope: the readers of ORCA outputs and XYZ files, the generator that writes
inputs and job scripts from a YAML file, and the experiment template with its
hooks.

Out of scope: ORCA itself, the job scheduler, and the job script that a user
hands to the generator.
