# `fhir-derm-pa` — Detailed Software Requirements & Architecture Specification

**Package Name:** `fhir-derm-pa`<br>
**Repository:** `cnusrini/fhir-derm-pa`<br>
**Version Target:** `v0.1.0` (Initial Public Release)<br>
**Primary Domain:** Healthcare Interoperability / HL7 FHIR R4 & R5 / Clinical Decision Support<br>
**Runtime Stack:** Python 3.10–3.12, `fhir.resources`, Pydantic v2, PyYAML, Typer, Rich<br>
**License:** Apache License 2.0 (`SPDX-License-Identifier: Apache-2.0`)<br>
**Repository Visibility:** **Public**

---

## 1. Project Overview & Problem Motivation

### 1.1 Executive Summary

`fhir-derm-pa` is a lightweight, offline Python library that compiles structured dermatology and specialty pharmacy clinical records into validated **HL7 FHIR R4/R5 `Bundle` resources**, enforces **cross-terminology semantic validation** (RxNorm, SNOMED CT, ICD-10-CM, LOINC, and UCUM), and evaluates **declarative YAML step-therapy policy graphs** before electronic prior authorization (ePA) transmission.

### 1.2 Statement of Need

Modern healthcare interoperability standards—including **HL7 FHIR R4/R5** and the **HL7 Da Vinci Prior Authorization Support (PAS) / Documentation Templates and Rules (DTR)** Implementation Guides—require clinical systems and payers to exchange structured `Bundle` payloads (`Patient`, `Condition`, `MedicationRequest`, `Observation`, `MedicationStatement`) when coordinating specialty medications. In dermatology and specialty pharmacy, assembling compliant FHIR bundles for high-cost biologics and JAK inhibitors (e.g., dupilumab, risankizumab, secukinumab, upadacitinib) introduces three recurring bottlenecks:

1. **Structural vs. Semantic Validation Gap:** Generic FHIR validators check JSON syntax and cardinality but do not verify whether medication codes resolve to active **RxNorm** concepts, diagnosis codes map to valid **SNOMED CT / ICD-10-CM** dermatology hierarchies, or severity scores (`PASI`, `EASI`, `IGA`, `BSA %`) use valid **LOINC** codes and **UCUM** units.
2. **Fragmented Step-Therapy Prerequisite Checks:** Payers enforce multi-step clinical rules (such as documented treatment failure across specific topical corticosteroid potency classes, phototherapy trials, minimum trial durations, and minimum body surface area thresholds) buried in unstructured PDF policies.
3. **Privacy & Reproducibility Friction in Clinical Audits:** Evaluating prior-authorization readiness across retrospective clinic cohorts requires a local privacy projection and human de-identification review and 100% synthetic test fixtures so clinical workflows can be benchmarked without exposing Protected Health Information (PHI).

`fhir-derm-pa` solves all three challenges with a deterministic, zero-network Python compiler, semantic terminology validator, and declarative YAML policy engine.

---

## 2. Engineering & Open-Source Quality Standards

To ensure high code quality, reproducibility, and effortless external adoption, the repository must enforce every standard below from `v0.1.0` onward:

- [ ] **Per-File SPDX License Headers:** Root `LICENSE` (`Apache-2.0`) plus `# SPDX-License-Identifier: Apache-2.0` at the top of **every `.py` source, benchmark, and test file**.
- [ ] **Multi-Platform Linux CI & Near-100% Coverage:** `.github/workflows/ci.yml` executes `pytest --cov=fhir_derm_pa` on **Ubuntu Linux** (plus macOS/Windows matrix checks) across Python `3.10`, `3.11`, and `3.12`, enforcing **`>= 95%` test coverage**.
- [ ] **Strict Static Typing & Linting:** 100% type-annotated public API passing `mypy --strict src/fhir_derm_pa`, `ruff check .`, and `ruff format --check .` with zero warnings.
- [ ] **Hosted Online Documentation Website:** Publicly hosted documentation site (`docs/` + `mkdocs.yml`) deployed via GitHub Pages covering installation, FHIR R4/R5 bundle profiles, ontology validation rules, YAML policy authoring, and full API reference.
- [ ] **100% Synthetic & Public-Safe Offline Fixtures:** `data/sample/` contains synthetic Synthea-style FHIR bundles so `pytest` and quickstart scripts execute offline in `< 5 seconds` with zero PHI or external terminology server dependencies.
- [ ] **Clean Source Distribution Packaging:** `python -m build` produces clean `.whl` and `.tar.gz` archives stripped of `.git`, `.DS_Store`, `._*`, or temporary artifacts.

---

## 3. Repository Directory Structure

```text
fhir-derm-pa/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   ├── feature_request.md
│   │   ├── good_first_issue.md
│   │   └── policy_template_request.md
│   └── workflows/
│       ├── ci.yml                    # Linux/macOS/Win matrix pytest + coverage (>=95%) + ruff + mypy
│       └── docs.yml                  # Auto-deploy MkDocs Material site to GitHub Pages
├── data/
│   └── sample/                       # 100% synthetic Synthea-style FHIR bundles (zero PHI)
│       ├── synthetic_psoriasis_bundle.json
│       └── synthetic_atopic_derm_bundle.json
├── policies/
│   ├── psoriasis_il17_il23_step_therapy.yaml
│   └── atopic_dermatitis_biologic_step_therapy.yaml
├── docs/
│   ├── index.md                      # Hero overview, pip install & 5-line quickstart
│   ├── fhir_bundle_spec.md           # Supported FHIR R4/R5 profiles & Da Vinci PAS alignment
│   ├── ontology_validation.md        # RxNorm, SNOMED CT, ICD-10-CM, LOINC & UCUM checks
│   ├── policy_authoring.md           # How to write declarative YAML step-therapy rule graphs
│   ├── anonymization.md              # Privacy projection limitations and human review guide
│   └── api_reference.md              # Auto-generated mkdocstrings API reference
├── paper/
│   ├── paper.md                      # Concise software manuscript (750–1,750 words)
│   ├── paper.bib                     # BibTeX citations (HL7 FHIR, Da Vinci PAS, RxNorm, SNOMED CT)
│   └── figures/
│       └── bundle_validation_pipeline.png
├── src/
│   └── fhir_derm_pa/
│       ├── __init__.py               # Public API exports (BundleBuilder, SemanticValidator, PolicyEngine)
│       ├── anonymizer.py             # Conservative allowlist privacy projection for human review
│       ├── builder.py                # Compiles Patient, Condition, MedicationRequest & Obs Bundles
│       ├── cli.py                    # Typer CLI (build-bundle, validate, evaluate-policy, anonymize)
│       ├── exceptions.py             # Custom FHIR schema, terminology & policy evaluation exceptions
│       ├── models.py                 # Pydantic v2 models (ClinicalCaseInput, ValidationReport, AuditVerdict)
│       ├── step_therapy.py           # Declarative YAML policy graph & prerequisite evaluator
│       └── validator.py              # Structural FHIR R4/R5 + RxNorm/SNOMED/LOINC/UCUM validator
├── tests/
│   ├── conftest.py                   # Shared synthetic patient, bundle & YAML policy fixtures
│   ├── test_anonymizer.py
│   ├── test_builder.py
│   ├── test_cli.py
│   ├── test_step_therapy.py
│   └── test_validator.py
├── CODE_OF_CONDUCT.md                # Contributor Covenant v2.1
├── CONTRIBUTING.md                   # Dev setup, ruff/mypy/pytest instructions & PR guide
├── LICENSE                           # Apache License 2.0
├── mkdocs.yml                        # MkDocs Material + mkdocstrings config
├── pyproject.toml                    # Hatchling build config, dependencies, Ruff & Pytest settings
├── README.md                         # Hero description, badges, quickstart & architecture table
└── REQUIREMENTS.md                   # Detailed software requirements specification
```

---

## 4. Detailed Functional Requirements

### 4.1 HL7 FHIR R4/R5 Bundle Compiler (`builder.py` & `models.py`)

- **FR-01 (Structured Clinical Input Schema — `fhir_derm_pa.models`):**
  - Define strict Pydantic v2 models (`ClinicalCaseInput`, `DiagnosisEntry`, `SeverityObservation`, `PriorMedicationTrial`, `RequestedTherapy`) accepting normalized clinical facts (compatible with upstream outputs from `derm-rx` and `sig-seq2seq`).
- **FR-02 (FHIR R4/R5 `Bundle` Compilation — `fhir_derm_pa.builder`):**
  - Construct valid HL7 FHIR `collection` and `message` `Bundle` JSON payloads linking:
    - `Patient` (demographics and synthetic/hashed identifier).
    - `Condition` (active dermatologic diagnosis coded with SNOMED CT and/or ICD-10-CM).
    - `Observation` (quantitative severity scores—`PASI`, `EASI`, `IGA`, and `BSA %`—coded with local metric identifiers or caller-reviewed LOINC bindings, and UCUM units).
    - `MedicationStatement` (historical prior-therapy trials including RxNorm codes, start/end dates, duration in days, and documented failure/intolerance status).
    - `MedicationRequest` (requested specialty biologic or targeted therapy with structured `dosageInstruction`).
    - `Claim` / `Coverage` stubs aligned with HL7 Da Vinci Prior Authorization Support (PAS) profiles.

### 4.2 Semantic Ontology & Terminology Validator (`validator.py`)

- **FR-03 (Structural + Semantic Validation Engine — `fhir_derm_pa.validator`):**
  - Validate structural FHIR R4/R5 resource compliance alongside deterministic terminology checks:
    - **Medication Bindings:** Verify `MedicationRequest` and `MedicationStatement` codes use valid RxNorm system URIs (`http://www.nlm.nih.gov/research/umls/rxnorm`) and optionally resolve against a local `rx-arrow` / `derm-rx` Parquet bundle to confirm active status and topical potency class.
    - **Diagnosis Bindings:** Verify `Condition` codes match valid SNOMED CT (`http://snomed.info/sct`) or ICD-10-CM (`http://hl7.org/fhir/sid/icd-10-cm`) code formats and expected dermatology value sets.
    - **Observation & Unit Bindings:** Verify `Observation` severity metrics use explicit local codes or caller-reviewed LOINC bindings (`http://loinc.org`) and exact UCUM units (`%` for Body Surface Area, `{score}` for PASI/EASI/IGA) within clinically valid score ranges (`PASI: 0–72`, `EASI: 0–72`, `IGA: 0–4`, `BSA: 0–100%`).

### 4.3 Declarative Step-Therapy Engine (`step_therapy.py`)

- **FR-04:** Load versioned, illustrative YAML policy graphs with named `all`, `any`, `diagnosis`, `severity` and `trial` nodes. Reject duplicate keys, aliases, executable tags, unknown fields, cycles, missing or unreachable nodes. Limit files to 128 KiB and graphs to 128 nodes.
- Evaluate each node once, including shared subgraphs, with `pass`, `fail` or `unknown` evidence states. Root outcomes map to `ready`, `not_ready`, `insufficient_data`; invalid imported bundles or unusable normalization evidence produce `invalid`.
- Severity uses the latest measurement on or before the explicit evaluation date. Same-day conflicts and stale measurements are unknown. Trial predicates count distinct RxNorm medications with qualifying class, outcome and elapsed duration; repeated entries do not inflate counts. End dates are exclusive.
- Emit policy ID/version, node results and validation diagnostics. Example policies are invented, not authoritative payer policies or clinical recommendations.

### 4.4 Privacy Projection (`anonymizer.py`)

- **FR-05:** Reconstruct an allowlist of coded clinical fields under new random IDs and rewritten subject references. Drop all dates, demographics, identifiers, narratives, attachments, dosage, extensions, unknown fields and administrative stubs. Return no source mapping or hash.
- Preserve base-resource structure where possible, while clearly documenting that removed dates and trial metadata destroy readiness evidence. Export medication orders as draft proposals and condition status as unknown.
- Do not claim automatic HIPAA Safe Harbor compliance. Coded patterns can remain identifying; human review and an actual-knowledge assessment are required before sharing.

### 4.5 Command-Line Interface (`cli.py`)

- **FR-06:** Provide `build-bundle`, `validate`, `evaluate-policy`, and `anonymize` commands over local JSON files, with explicit R4/R5 selection and optional output paths.
- Write machine-readable JSON to stdout, diagnostics to stderr. Exit 0 for success/ready, 1 for invalid reports or non-ready verdicts, and 2 for input, configuration or I/O errors. Avoid echoing clinical input in validation errors.

### 4.6 Reproducible Examples

- **FR-07:** Ship entirely invented psoriasis and atopic dermatitis normalized cases plus generated R4 and R5 bundles. Provide a deterministic regeneration script and offline positive, negative and missing-evidence tests. Example dosage values are not prescribing instructions.

## 5. Acceptance Criteria and Scope Decisions

The original supplied text omitted the remainder of Section 4, Section 5 and part of Section 6. Sections 4.3–5 record implementation decisions made for v0.1.0 rather than reconstructed source text.

1. `pytest` must pass offline, with socket connections blocked and branch-inclusive coverage >=95%. The small fixture suite should execute in under five seconds excluding dependency installation.
2. `ruff check .`, `ruff format --check .`, and `mypy --strict src/fhir_derm_pa` must pass. Every Python source/test/script has an Apache-2.0 SPDX header.
3. `python -m build` produces one wheel and one source archive, including the offline R4 schema and third-party NOTICE, with no cache, Git, bytecode or OS junk. A wheel installation must run the CLI outside the checkout.
4. CI covers Ubuntu, macOS and Windows on Python 3.10–3.12. MkDocs builds strictly and the docs workflow deploys through GitHub Pages after repository configuration.
5. R4 uses the published, bundled HL7 4.0.1 JSON Schema; R5 uses `fhir.resources`. R4B is not relabeled R4. Full FHIRPath invariants, IG validation and PAS/DTR submission conformance are outside v0.1.0.
6. Canonical terminology URIs supersede the shortened domains in the supplied draft. RxNorm active status requires an explicit local catalog. The diagnosis allowlist is a demonstration subset, not a full ontology. No unverified LOINC mappings are invented; local severity codes produce visible warnings. Reviewed mappings can be passed to the Python builder and validator.
7. Parquet/direct upstream adapters, PyPI publication, DTR population and a browser sandbox remain later milestones. The initial manuscript is a factual draft without a claimed clinical study or archival DOI.
8. The privacy helper is a conservative projection, not a guarantee of de-identification. No runtime operation performs network access.

## 6. Community Contribution Ideas

- **[good first issue] Additional Specialty Policy Templates (`policies/`):** Contribute declarative YAML step-therapy rule templates for hidradenitis suppurativa, alopecia areata, and vitiligo targeted therapies.
- **[enhancement] HL7 Da Vinci DTR QuestionnaireResponse Auto-Populator:** Automatically map Observation (PASI/EASI/BSA) and MedicationStatement entries from a Bundle into pre-filled FHIR QuestionnaireResponse payloads.
- **[enhancement] Direct derm-rx & sig-seq2seq Pipeline Adapter:** Add a convenience connector allowing ClinicalCaseInput to ingest parsed SigInstruction and topical potency objects directly from sig-seq2seq and derm-rx.
- **[demo] SMART on FHIR / Streamlit Sandbox App:** Build a zero-setup browser sandbox where users load synthetic patient bundles and inspect FHIR validation diagnostics and step-therapy readiness verdicts interactively.

## 7. Phased Development Milestones

1. **v0.1.0 (Initial Public Release):** Initialize public repository (`cnusrini/fhir-derm-pa`) with folder layout, `REQUIREMENTS.md`, Apache-2.0 license (per-file SPDX headers), `models.py`, `builder.py`, `validator.py`, `step_therapy.py`, synthetic psoriasis/atopic dermatitis bundles, pytest CI (`>= 95%` coverage), and MkDocs site.
2. **v0.2.0 (rx-arrow / derm-rx Integration & PyPI Release):** Connect optional local RxNorm/potency validation hooks, expand YAML policy library, and publish `fhir-derm-pa` on PyPI.
3. **v0.3.0 (Da Vinci DTR Adapter & Community Adoption):** Add QuestionnaireResponse auto-population, onboard external PRs via good first issue tickets, and deploy interactive Streamlit sandbox.
4. **v1.0.0 (Archival Release & Software Manuscript):** Finalize software manuscript (`paper/paper.md`), archive release on Zenodo with DOI, and publish reproducible benchmark artifacts.
