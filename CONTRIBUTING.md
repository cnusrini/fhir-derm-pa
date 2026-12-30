# Contributing

Join the [Discord community](https://discord.gg/DfKbAwmNG) to discuss an issue and
coordinate work. New contributors do not need write access to this repository.
Use invented records for examples, tests and issue reports.

## Fork, set up and open a pull request

1. Fork [cnusrini/fhir-derm-pa](https://github.com/cnusrini/fhir-derm-pa/fork)
   into your own GitHub account.
2. Clone **your fork**, add the upstream repository, and branch from upstream `dev`:

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/fhir-derm-pa.git
cd fhir-derm-pa
git remote add upstream https://github.com/cnusrini/fhir-derm-pa.git
git fetch upstream
git switch -c feature/fix-readiness-evidence upstream/dev
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev,docs]'
```

Replace `YOUR-GITHUB-USERNAME` and choose a branch name describing your change.
Use Python 3.10–3.12. The `origin` remote points to your fork; `upstream` points to
the maintained project. To incorporate subsequent upstream changes, run
`git fetch upstream` followed by `git merge upstream/dev` on your feature branch.

3. Make the change, run the checks below, commit using **your own identity**, and
   push to your fork:

```bash
git add PATHS-YOU-CHANGED
git commit -m "Describe the resulting behavior"
git push -u origin feature/fix-readiness-evidence
```

4. Open a pull request with **base repository `cnusrini/fhir-derm-pa`, base branch
   `dev`**, and your fork/feature branch as the head. Link the issue and explain
   the problem, resulting behavior and checks performed. A first-time fork's CI
   may await maintainer approval; you do not need repository access to contribute.

## Maintainer integration

Maintainers develop on the existing reusable feature branch, integrate verified
work into `dev`, then promote `dev` into `main`. The owner manages releases and
main-branch merges. This upstream branch arrangement does not restrict feature
branches in contributors' forks. CI runs for pull requests and upstream feature,
dev and main pushes; documentation deploys from main.

## Development checks

Run from the checkout with your environment activated:

```bash
pytest
ruff check .
ruff format --check .
mypy --strict src/fhir_derm_pa
mkdocs build --strict
python -m build
python scripts/check_distribution.py
```

CI enforces at least 95% branch-inclusive coverage and tests Linux, macOS and
Windows. The distribution check installs the built wheel without dependencies
into a temporary location and runs the packaged quickstart outside the checkout.

Add `# SPDX-License-Identifier: Apache-2.0` to every new Python file. Keep public
functions annotated. Add regression tests for clinical logic changes and document
validation limitations. Regenerate synthetic bundles with
`python scripts/generate_samples.py` after changing compilation or cases.

For new policy templates, provide public source references, effective dates and
review provenance; examples remain illustrative until independently reviewed.
Never upload real patient records, credentials, licensed terminology datasets or
identifying screenshots. Tests and reports must use invented examples.

Follow [our code of conduct](CODE_OF_CONDUCT.md). Send privacy or security findings
through the private process in [SECURITY.md](SECURITY.md), rather than public issues.
