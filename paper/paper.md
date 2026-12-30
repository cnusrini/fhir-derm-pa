---
title: 'fhir-derm-pa: offline dermatology FHIR bundle preparation and illustrative readiness graphs'
tags:
  - Python
  - FHIR
  - dermatology
  - prior authorization
  - interoperability
authors:
  - name: Srinivas Babu Ratnam
affiliations: []
date: 30 December 2026
bibliography: paper.bib
---

No institutional affiliation has been supplied. This document remains a manuscript draft.

# Summary

`fhir-derm-pa` is a Python library for compiling normalized dermatology cases into
linked HL7® FHIR® R4 and R5 bundles and evaluating explicit prerequisite graphs.
Its initial release combines strict clinical input models, version-specific
resource construction, offline structural checks, narrow terminology bindings,
three-valued policy evaluation and a conservative privacy projection. A local
command-line interface exposes the same operations using JSON files. All bundled
examples are invented, and the test suite blocks socket connections. The software
is intended for reproducible developer experiments and preparation workflows,
with the limitations of each validation layer visible in machine-readable reports.

# Statement of need

Specialty medication preparation often requires facts distributed across
diagnoses, severity measurements, treatment histories and medication orders.
FHIR provides standardized resource shapes for exchanging these facts [@fhirr4;
@fhirr5]. Producing a bundle, however, does not establish that a medication code
has been verified against an active terminology release, that a severity unit
matches the measurement, or that a prerequisite has sufficient supporting
evidence. These distinctions matter when building repeatable examples and
reviewing why an automated readiness result was produced.

The software addresses this developer-facing gap through a compact local
pipeline. It does not replace a payer's prior-authorization system, a complete
FHIR implementation-guide validator or clinical review. In particular, the
included policies are illustrative graphs with invented thresholds, rather than
representations of payer coverage decisions. The Da Vinci Prior Authorization
Support implementation guide [@pas] motivates the broader integration setting;
this release includes only illustrative Claim and Coverage stubs and asserts no
PAS profile conformance.

# Design and implementation

![Offline validation pipeline](figures/bundle_validation_pipeline.png)

A `ClinicalCaseInput` contains one patient identifier, an explicit evaluation
date, diagnosis codes, dated numerical severity observations, completed medication
trials and a requested therapy with structured dosage. Pydantic models reject
unknown fields, string-to-number coercions, non-finite scores, inconsistent trial
dates and facts dated after the evaluation point. The explicit date allows
historical synthetic examples to retain their meaning independently of the wall
clock. Trial durations use elapsed days with the end date excluded.

The bundle builder assigns reproducible UUID links to resource labels under the
supplied patient identifier. These links support repeatable output comparisons;
they are not a privacy transformation. R4 medication representations and R5
CodeableReference representations are emitted separately. Message bundles include
a MessageHeader as their first entry. The optional stubs link a minimal patient,
provider, payer and coverage, without adding unsupported implementation-guide
profile declarations.

Structural validation uses the bundled, unmodified HL7 R4 JSON Schema for version
4.0.1 and `fhir.resources` models for R5. This avoids confusing R4B with R4 while
retaining Pydantic v2 clinical inputs. Neither mechanism is presented as enforcing
all FHIRPath invariants or implementation-guide requirements. Local semantic
checks add reference resolution, one-patient and one-request constraints,
canonical coding systems, score bounds and exact severity units. Only explicitly
active, confirmed imported diagnoses qualify; negative or uncertain assertions
are excluded. Prohibited medication orders block readiness, and valid unrelated
chart records are ignored with warnings after structural/reference checks.

Terminology support is intentionally explicit. RxNorm numeric syntax and system
identifiers are checked, while existence and active status require a caller's
local catalog [@rxnorm]. Diagnosis code syntax is checked without a concept allowlist. Existence and
semantic verification require independent terminology review; full SNOMED CT
subsumption is outside scope [@snomed]. PASI, EASI, IGA
and affected BSA percentage have local metric codes by default. A caller may
configure independently reviewed LOINC equivalents, but the software does not
invent an equivalence or infer it from display text. Warnings preserve these
limitations alongside otherwise structurally acceptable output.

# Policy evaluation

Policies are versioned YAML graphs with named nodes, a root and five node kinds:
all, any, diagnosis, severity and trial. The loader rejects cycles, unknown or
unreachable nodes, duplicate keys, YAML aliases and incompatible predicate
fields. Size and node-count bounds constrain configuration complexity. No Python
expressions are evaluated, and YAML construction uses a safe loader.

Each node produces pass, fail or unknown. An all node fails when any child fails;
an any node passes when any child passes. Otherwise unknown evidence propagates
before a definitive remaining outcome. Severity checks select the latest eligible
measurement, treating stale or same-day conflicting values as unknown. Trial
checks count distinct medications with qualifying durations and outcomes, so
repeated records for one medication cannot satisfy a multi-medication count.

The root produces ready, not_ready or insufficient_data. Imported bundles are
validated and normalized first; malformed or unusable dated evidence produces an
invalid verdict. Results retain policy identity, version and individual node
outcomes for review. The readiness label describes only the supplied graph's
prerequisites and never represents payer authorization.

# Privacy and reproducibility

The privacy helper reconstructs only recognized coded clinical fields, replaces
IDs with new random UUIDs and drops dates, demographics, arbitrary text,
attachments, dosage and extensions. It returns no mapping to source identifiers.
Removing these fields intentionally prevents readiness-preserving round trips.
The resulting clinical patterns can still carry re-identification risk. The
helper therefore does not make a HIPAA Safe Harbor determination or perform the
actual-knowledge assessment described in HHS guidance [@hhs]. Public reports and
fixtures must remain synthetic.

Reproducibility is supported through committed case inputs and generated bundles
for both releases, offline tests, strict typing and automated distribution
checks. Continuous integration is configured across Python 3.10–3.12 and Linux,
macOS and Windows, with a minimum coverage gate of 95%. These checks verify
implemented behavior, not real-world clinical effectiveness. No patient cohort,
payer acceptance study or clinical outcome claim is made. Future work includes
reviewed local terminology adapters, broader policy examples and DTR integration,
with independent validation needed before clinical deployment.
