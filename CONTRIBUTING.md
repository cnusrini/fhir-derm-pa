# Contributing

Use Python 3.10–3.12 and install with `python -m pip install -e '.[dev,docs]'`.
Run `pytest`, `ruff check .`, `ruff format --check .`,
`mypy --strict src/fhir_derm_pa`, `mkdocs build --strict`, and `python -m build`.
CI applies these checks, including at least 95% branch-inclusive coverage.

Add `# SPDX-License-Identifier: Apache-2.0` to every new Python file. Keep public
functions annotated. Add regression tests for clinical logic changes and document
any validation limitation. Regenerate synthetic bundles with
`python scripts/generate_samples.py` after changing compilation.

Open an issue describing the intended change, then a pull request with the problem,
resulting behavior and validation performed. Small focused changes are welcome.
For new policy templates, provide public source references, effective dates and
review provenance; examples remain illustrative until independently reviewed.
Never upload real patient records, credentials, licensed terminology datasets, or
identifying screenshots. Tests and bug reports must use invented examples.

Follow [our code of conduct](CODE_OF_CONDUCT.md). Security or privacy-sensitive
reports should go through the repository owner's GitHub profile contact options;
do not put sensitive evidence in a public issue.
