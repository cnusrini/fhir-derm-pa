# fhir-derm-pa

[![CI](https://github.com/cnusrini/fhir-derm-pa/actions/workflows/ci.yml/badge.svg)](https://github.com/cnusrini/fhir-derm-pa/actions/workflows/ci.yml)
[![Docs](https://github.com/cnusrini/fhir-derm-pa/actions/workflows/docs.yml/badge.svg)](https://cnusrini.github.io/fhir-derm-pa/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Compile structured dermatology cases into linked **HL7® FHIR® R4/R5 bundles**, check
explicit offline terminology bindings, and evaluate illustrative YAML step-therapy
readiness rules. Python 3.10–3.12. No runtime network calls or terminology server.

Version **0.1.0** is an initial developer release. Outputs support preparation and
review; they are not payer approvals or treatment recommendations. Claim/Coverage
examples do not assert Da Vinci PAS profile conformance.

## How it connects to a dermatologist's EMR

The intended integration runs `fhir-derm-pa` locally on the clinic server, alongside
the EMR's prescribing workflow. Bundle compilation, validation and policy evaluation
run offline, without sending patient data to external cloud APIs.

For example, when a dermatologist clicks **Prescribe Biologic** for a therapy such
as Skyrizi, an EMR adapter could collect structured chart evidence and evaluate it
against a reviewed policy graph. A green/amber badge on the prescribing screen
could show:

- **PA Ready — configured prerequisites met:** `AuditVerdict.status == "ready"`.
- **Evidence needs review:** failed or unknown rule results identify prerequisites
  needing attention, such as a missing severity assessment or treatment-trial
  documentation, so the clinician can review the chart while the patient is present.

This is an integration use case; the EMR adapter and prescribing-screen badge are
not included in v0.1.0. The current library returns structured verdicts and node
results. A `ready` verdict applies to the supplied policy graph, rather than all
payer submission requirements. Electronic submission requires a separately
implemented, validated EMR/ePA integration; the bundled policies are illustrative.

## Install from source

```bash
git clone https://github.com/cnusrini/fhir-derm-pa.git
cd fhir-derm-pa
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
python -m pip install -e '.[dev,docs]'
```

PyPI publication is planned for v0.2.0. Installation needs dependencies; subsequent
library, CLI and test execution is offline.

## Five-line quickstart

Run from the repository root after installation:

```python
from pathlib import Path
from fhir_derm_pa import BundleBuilder, ClinicalCaseInput, PolicyEngine

case = ClinicalCaseInput.model_validate_json(
    Path("data/sample/synthetic_psoriasis_case.json").read_text()
)
bundle = BundleBuilder("R4").build(case)
print(
    PolicyEngine.from_yaml("policies/psoriasis_il17_il23_step_therapy.yaml")
    .evaluate_bundle(bundle)
    .status
)
```

Expected output: `ready`. Every included case is invented. Example doses and rules
are test data, not prescribing instructions or a reproduction of a payer policy.

## CLI

```bash
fhir-derm-pa build-bundle data/sample/synthetic_psoriasis_case.json -o /tmp/derm-bundle.json
fhir-derm-pa validate /tmp/derm-bundle.json
fhir-derm-pa evaluate-policy /tmp/derm-bundle.json -p policies/psoriasis_il17_il23_step_therapy.yaml
fhir-derm-pa anonymize /tmp/derm-bundle.json -o /tmp/derm-review.json
```

Pass `--fhir-version R5` consistently when building and reading R5. Add `--message`
and/or `--pas-stubs` when building. Successful commands emit JSON only to stdout
unless `-o` is used. Exit codes: `0` success/ready, `1` invalid validation report or
non-ready policy verdict, `2` input/configuration/I/O error.

## Architecture

| Component | Responsibility |
| --- | --- |
| `models` | Strict Pydantic v2 clinical inputs, score bounds and date checks |
| `builder` | Stable UUID links; version-specific medication fields; optional stubs |
| `validator` | Bundled HL7 4.0.1 schema for R4; `fhir.resources` for R5; semantic checks |
| `step_therapy` | Bounded acyclic all/any graphs and diagnosis/severity/trial predicates |
| `anonymizer` | Conservative coded-field projection with fresh random IDs |
| `cli` | Local JSON files, safe YAML, machine-readable diagnostics and exit codes |

### Explicit validation scope

- RxNorm canonical URI and numeric syntax are checked. Concept existence, active
  status and potency are **unverified** unless a caller supplies a local catalog.
- The diagnosis allowlist contains two SNOMED CT identifiers and four ICD-10-CM
  codes for demonstration. It does not implement subsumption or a complete ontology.
- PASI/EASI/IGA/BSA use explicit local codes by default. No unverified LOINC
  equivalences are fabricated. A reviewed, one-to-one LOINC mapping can be supplied
  to `BundleBuilder` and `SemanticValidator` in Python.
- UCUM quantities and the four supported scale bounds are checked. Full FHIRPath
  invariants, implementation-guide profiles and payer-specific constraints are
  outside this release. Validation reports retain warnings for unverified bindings.
- Readiness checks consume one patient and one active MedicationRequest. Missing,
  stale or conflicting evidence yields `insufficient_data`; invalid evidence yields
  `invalid`. Rules inspect the latest eligible severity measurement and count distinct
  medications. Trial duration is elapsed days, with the end date exclusive.
- The privacy export removes all dates, free text, identifiers and unknown fields,
  and consequently loses readiness evidence. It is **not automatic HIPAA Safe Harbor
  certification**. Human review and an actual-knowledge assessment remain necessary.

Read the [documentation](https://cnusrini.github.io/fhir-derm-pa/),
[requirements and implementation decisions](REQUIREMENTS.md), and
[contribution guide](CONTRIBUTING.md).

## Development

```bash
pytest                         # includes branch coverage and a >=95% gate
ruff check .
ruff format --check .
mypy --strict src/fhir_derm_pa
mkdocs build --strict
python -m build
python scripts/generate_samples.py
```

Tests block socket connections. CI tests Python 3.10, 3.11 and 3.12 on Ubuntu,
macOS and Windows, and builds distributions and documentation. The docs workflow
publishes to GitHub Pages when repository Pages is configured for GitHub Actions.

## License and attribution

Source code is Apache-2.0. The bundled HL7 R4 schema has its own CC0 attribution in
[NOTICE](NOTICE). Terminologies retain their respective owners' terms; no complete
licensed terminology release is redistributed. HL7 and FHIR are registered
trademarks of Health Level Seven International. Their use does not constitute HL7
endorsement.
