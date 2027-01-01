# fhir-derm-pa

[![CI](https://github.com/cnusrini/fhir-derm-pa/actions/workflows/ci.yml/badge.svg)](https://github.com/cnusrini/fhir-derm-pa/actions/workflows/ci.yml)
[![Docs](https://github.com/cnusrini/fhir-derm-pa/actions/workflows/docs.yml/badge.svg)](https://cnusrini.github.io/fhir-derm-pa/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Compile structured dermatology cases into linked **HL7® FHIR® R4/R5 bundles**, check
explicit offline terminology bindings, and evaluate illustrative YAML step-therapy
readiness rules. Python 3.10–3.12. No runtime network calls or terminology server.

The latest published release is **0.1.0**. `main` now develops **0.1.1.dev0**;
new discontinuation features below require the source installation. Outputs support preparation and
review; they are not payer approvals or treatment recommendations. Claim/Coverage
examples do not assert Da Vinci PAS profile conformance.

## Start here

**[Read the full documentation](https://cnusrini.github.io/fhir-derm-pa/)** for
FHIR bundles, terminology checks, policy authoring, privacy guidance and the API
reference. Use this README as the starting point for setup, usage and development.

| I want to… | Start here |
| --- | --- |
| Understand the problem and business needs | [Why a pre-flight check helps](#why-a-pre-flight-check-helps) · [Business requirements](REQUIREMENTS.md) |
| Set up the project locally | [Installation and environment setup](#install-from-source) |
| Run an example or execute commands | [Quickstart](#five-line-quickstart) · [CLI commands](#cli) |
| Run tests or contribute changes | [Development checks](#development) · [Contribution guide](CONTRIBUTING.md) |
| Find my way around the code | [Repository structure](#repository-structure) · [Architecture](#architecture) |
| Use the Python library | [API reference](https://cnusrini.github.io/fhir-derm-pa/api_reference/) |
| Write a readiness policy | [Policy authoring guide](https://cnusrini.github.io/fhir-derm-pa/policy_authoring/) |
| Understand supported formats and validation | [FHIR bundles](https://cnusrini.github.io/fhir-derm-pa/fhir_bundle_spec/) · [Terminology checks](https://cnusrini.github.io/fhir-derm-pa/ontology_validation/) |
| Review privacy handling | [Privacy projection guide](https://cnusrini.github.io/fhir-derm-pa/anonymization/) |
| Ask questions, collaborate or report a problem | [Discord](https://discord.gg/DfKbAwmNG) · [GitHub issues](https://github.com/cnusrini/fhir-derm-pa/issues) |

## Why a pre-flight check helps

**Before:** A clinic submits a specialty-medication request, then discovers during
review that a BSA percentage was missing, a diagnosis was coded incorrectly, or a
required topical treatment trial lacked duration and outcome documentation.
Repeated chart review and resubmission can delay access to treatment.

**With `fhir-derm-pa`:** The clinic can check structured evidence locally before
submission, much like a tax-software auditor checks a return before filing.
Readable YAML graphs express the prerequisites to evaluate, and per-rule results
show which checks passed, failed or lack sufficient evidence. An EMR adapter could
translate these results into an actionable message such as “Missing: second
topical steroid trial of at least 28 days.” Actual payer policies need independent
review and configuration; the shipped templates are illustrative.

The builder packages diagnoses, severity measurements, prior medication trials and
the requested therapy into linked FHIR R4/R5 resources. Structural checks and
explicit terminology bindings run offline, with warnings where terminology has
not been verified. See [validation scope](#explicit-validation-scope) for the
local-catalog and reviewed-mapping requirements. No latency benchmark has yet
established a sub-15-ms guarantee. Use [Benchmark locally](#benchmark-locally) to
measure your own environment.

## Illustrative psoriasis workflow

Consider an invented patient with plaque psoriasis affecting the elbows, knees and
scalp. A dermatologist is considering risankizumab (Skyrizi), and a hypothetical
plan's reviewed policy requires:

1. A documented plaque psoriasis diagnosis, coded as ICD-10-CM `L40.0`, with severity
   supported separately by chart evidence.
2. BSA of at least 10% or PASI of at least 10.
3. Documented failure of two high-potency topical corticosteroid trials, each lasting
   at least 28 days.
4. A negative TB screening result within the preceding 365 days.

These are example policy predicates, not a statement of any insurer's requirements
or clinical screening guidance.

**Pre-flight review:** Suppose the chart contains BSA = 14% and two qualifying trial
records, but no linked TB result. The intended integrated workflow would flag the
missing screening evidence before submission. In v0.1.0, configurable rules can
check the diagnosis, severity and distinct medication-trial counts and durations.
Potency classes must be supplied and, when available, checked against a local
catalog. The shipped psoriasis template requires one trial; a two-trial example
would require `min_count: 2` and an appropriate class binding.

**Evidence completion and packaging:** The current builder links `Patient`,
`Condition`, severity `Observation`, historical `MedicationStatement` and
`MedicationRequest` resources. The engine returns `AuditVerdict.status == "ready"`
when its configured prerequisites pass, retaining any validation warnings.

TB laboratory observations, negative-result interpretation and screening-recency
rules are proposed extensions and are not implemented in v0.1.0. Attaching a lab
result alone therefore does not make this full example executable today. A future
adapter would need a verified test-specific LOINC binding and result interpretation,
plus a validated ePA submission integration before transmitting to an insurer.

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

## Install the release artifact

Install the wheel without cloning the repository (Python 3.10–3.12):

```bash
python -m pip install https://github.com/cnusrini/fhir-derm-pa/releases/download/v0.1.0/fhir_derm_pa-0.1.0-py3-none-any.whl
```

The wheel includes both illustrative policies and synthetic case inputs. PyPI
publication is planned for v0.2.0. Installation downloads dependencies; library
and CLI operations then run offline.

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

Run from any directory after installing the package, including the release wheel:

```python
from fhir_derm_pa import BundleBuilder, PolicyEngine, load_example_case

case = load_example_case("psoriasis")
bundle = BundleBuilder("R4").build(case)
verdict = PolicyEngine.builtin("psoriasis").evaluate_bundle(bundle)
print(verdict.status)
```

Expected output: `ready`. Every included case is invented. Example doses and rules
are test data, not prescribing instructions or a reproduction of a payer policy.

## Coded discontinuation evidence (development)

[Issue #13](https://github.com/cnusrini/fhir-derm-pa/issues/13) adds a first-class
`PriorMedicationTrial.discontinuation_reason` with `failed`, `not_tolerated`,
`contraindicated` or `never_dispensed`. Non-use records do not invent exposure
dates. A never-dispensed prescription never counts as a completed step.

Early intolerance is accepted only when a policy explicitly sets an appropriate
`intolerance_min_days`; contraindication bypasses require
`allow_contraindication: true`. A bypass remains distinguishable from a completed
trial. Missing reasons produce specific findings naming the affected RxNorm
medication, rather than an unrelated missing-diagnosis finding. Legacy coded
failure/intolerance inputs have an exact compatibility mapping; prose is never
interpreted as evidence.

See the [policy guide](https://cnusrini.github.io/fhir-derm-pa/policy_authoring/#coded-discontinuation-evidence-development)
and [synthetic cases A–E](data/sample/discontinuation_cases.json). These features
are available from `main` source, while the release-artifact installation above
continues to install the published v0.1.0.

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

## Repository structure

```text
fhir-derm-pa/
├── .github/
│   ├── ISSUE_TEMPLATE/             # Bug, feature and policy contribution templates
│   └── workflows/
│       ├── ci.yml                 # Platform/Python matrix and packaging checks
│       └── docs.yml               # GitHub Pages documentation deployment
├── data/
│   └── sample/                    # Invented case inputs and generated R4/R5 bundles
├── policies/
│   ├── psoriasis_il17_il23_step_therapy.yaml
│   └── atopic_dermatitis_biologic_step_therapy.yaml
├── docs/
│   ├── index.md
│   ├── fhir_bundle_spec.md
│   ├── ontology_validation.md
│   ├── policy_authoring.md
│   ├── anonymization.md
│   └── api_reference.md
├── paper/
│   ├── paper.md                   # Initial software manuscript draft
│   ├── paper.bib
│   └── figures/
│       └── bundle_validation_pipeline.png
├── scripts/
│   ├── benchmark_pipeline.py      # Offline timings with validated inputs
│   ├── generate_samples.py        # Rebuild deterministic synthetic bundles
│   └── check_distribution.py      # Verify SPDX headers and archive contents
├── src/
│   └── fhir_derm_pa/
│       ├── __init__.py            # Public API exports
│       ├── models.py              # Strict clinical inputs and reports
│       ├── builder.py             # Linked FHIR R4/R5 bundle construction
│       ├── validator.py           # Structural and supported semantic checks
│       ├── terminology.py         # Canonical systems and explicit local bindings
│       ├── step_therapy.py        # YAML graph loading and readiness evaluation
│       ├── anonymizer.py          # Conservative coded-field privacy projection
│       ├── cli.py                 # Local JSON command-line workflows
│       ├── examples.py            # Shipped case and policy loaders
│       ├── exceptions.py
│       ├── py.typed               # Typed-package marker
│       └── schemas/
│           └── r4.schema.json     # Bundled HL7 R4 schema for offline validation
├── tests/                         # Offline regression tests and synthetic fixtures
├── CITATION.cff                   # Versioned software citation
├── SECURITY.md                    # Private reporting and supported release
├── CHANGELOG.md                   # Release changes and limitations
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── LICENSE                        # Apache-2.0
├── NOTICE                         # Third-party schema attribution
├── REQUIREMENTS.md                # Business needs and acceptance criteria
├── README.md
├── mkdocs.yml
└── pyproject.toml                 # Packaging, dependencies and quality-check settings
```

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
- Canonical SNOMED CT and ICD-10-CM code syntax is checked without a hard-coded
  concept allowlist. Concept existence and clinical meaning remain unverified;
  policies explicitly list accepted codes and may use `any` for reviewed alternatives.
  No automatic equivalence or SNOMED subsumption is inferred.
- PASI/EASI/IGA/BSA use explicit local codes by default. No unverified LOINC
  equivalences are fabricated. A reviewed, one-to-one LOINC mapping can be supplied
  to `BundleBuilder` and `SemanticValidator` in Python.
- UCUM quantities and the four supported scale bounds are checked. Full FHIRPath
  invariants, implementation-guide profiles and payer-specific constraints are
  outside this release. Validation reports retain warnings for unverified bindings.
- Readiness checks consume one patient and one active order. `doNotPerform: true`
  blocks readiness. Imported diagnoses must be explicitly active and confirmed;
  missing, refuted, entered-in-error or conflicting verification never counts.
  Normalized `DiagnosisEntry` defaults to confirmed as a caller assertion.
- Valid unrelated chart resources, observations and ongoing medications are ignored
  with warnings. All resources still undergo FHIR structural validation and reference
  checks. Ambiguous patients/orders remain errors. Unreviewed labs can coexist in a
  chart but do not establish TB screening readiness.
- Missing,
  stale or conflicting evidence yields `insufficient_data`; invalid evidence yields
  `invalid`. Rules inspect the latest eligible severity measurement and count distinct
  medications. Trial duration is elapsed days, with the end date exclusive.
  Trial `max_age_days` is optional and measured from completion to `as_of`;
  both shipped templates use 365 days. Missing distinct trials yield insufficient
  data whether zero or one is supplied; sufficient explicitly nonqualifying records
  yield not ready. In development, coded non-use never counts, and intolerance or
  contraindication exceptions require explicit policy settings.
- The privacy export removes all dates, free text, identifiers and unknown fields,
  and consequently loses readiness evidence. It is **not automatic HIPAA Safe Harbor
  certification**. Human review and an actual-knowledge assessment remain necessary.

## Community and collaboration

Join the [Discord community](https://discord.gg/DfKbAwmNG) to ask questions, share
ideas, discuss integrations and collaborate on contributions.

## Development

After completing the [installation steps](#install-from-source), run these checks
from the repository root with the project environment activated:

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

### Benchmark locally

`scripts/benchmark_pipeline.py` measures the offline pipeline on the committed
synthetic cases and policies. It makes no network calls. Results depend on your
hardware, Python build and installed packages, so treat them as
environment-specific measurements, not as a latency guarantee.

Validation uses the matching committed fixture for each release: the R4
`*_bundle.json` files and R5 `*_bundle_r5.json` files. Both text and JSON reports
identify these inputs. Invalid validation or end-to-end results abort the command
with a nonzero exit status before any timing report is printed. The timed calls
include this result check; no separate validation pass warms the first call.

```bash
python scripts/benchmark_pipeline.py                     # 10 warmed samples, p95
python scripts/benchmark_pipeline.py --iterations 25 --json
```

For each FHIR version and synthetic case, the script reports the first call and
warmed repeated calls (median and p95 by nearest-rank) using
`time.perf_counter_ns()`. The labels mean:

- `build`: `BundleBuilder.build(case)`. The public builder validates its output,
  so validation is included in this label.
- `validate`: `SemanticValidator.validate(bundle)` on the committed sample bundle.
- `policy`: `PolicyEngine.evaluate(case)` on the normalized case (no validation).
- `end_to_end`: `BundleBuilder.build(case)` then
  `PolicyEngine.evaluate_bundle(bundle, SemanticValidator(version))`. The builder
  validates once, and `evaluate_bundle` validates again before normalizing and
  evaluating the policy, so this path includes validation twice.

A first call can include lazy imports and schema setup, and shared module caches
warmed by an earlier operation stay warm for the next one. Example output (your
numbers will differ):

```text
fhir-derm-pa pipeline benchmark
Environment-specific measurements; not a latency guarantee.
python: CPython 3.12.3
package: fhir_derm_pa 0.1.0
platform: Linux-7.0.0-38-generic-x86_64-with-glibc2.39
iterations: 3 warmed (warm-up: 1), percentile: p95 (nearest-rank), timer: time.perf_counter_ns
inputs: data/sample/synthetic_psoriasis_case.json, data/sample/synthetic_atopic_derm_case.json and policies/psoriasis_il17_il23_step_therapy.yaml, policies/atopic_dermatitis_biologic_step_therapy.yaml

R4 / psoriasis
  build      first    50.680 ms  median     2.400 ms  p95     2.443 ms  (n=3)
  validate   first     2.301 ms  median     2.313 ms  p95     2.684 ms  (n=3)
  policy     first     0.058 ms  median     0.017 ms  p95     0.017 ms  (n=3)
  end_to_end first     5.116 ms  median     5.186 ms  p95     5.248 ms  (n=3)
```

## Citation, security and releases

Use [CITATION.cff](CITATION.cff) to cite this software. See the
[changelog](CHANGELOG.md), [tagged releases](https://github.com/cnusrini/fhir-derm-pa/releases)
and [private security reporting policy](SECURITY.md). The manuscript in
[paper/paper.md](paper/paper.md) remains a draft, not a published paper.

## License and attribution

Source code is Apache-2.0. The bundled HL7 R4 schema has its own CC0 attribution in
[NOTICE](NOTICE). Terminologies retain their respective owners' terms; no complete
licensed terminology release is redistributed. HL7 and FHIR are registered
trademarks of Health Level Seven International. Their use does not constitute HL7
endorsement.
