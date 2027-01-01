# Changelog

## 0.1.1.dev0 — Unreleased

- Issue #13: add coded discontinuation reasons (`failed`, `not_tolerated`,
  `contraindicated`, `never_dispensed`), optional notes and documentation dates.
- Keep non-use separate from exposure; never-dispensed medication never satisfies
  a step. Missing reasons produce medication-specific insufficient-data findings.
- Add explicit intolerance-duration and contraindication-bypass policy options;
  defaults do not waive trial duration or permit contraindication bypasses.
- Preserve legacy coded failure/intolerance inputs by exact, documented migration;
  contradictory or unsupported codes are invalid. No free-text interpretation.
- Preserve reasons in R4/R5 extensions and return structured per-medication findings.
  Notes are omitted from findings and conservative privacy exports.
- Include all five synthetic pharmacy cases and exercise them in installed-wheel checks.


## 0.1.0 — 2026-12-30

### Included

- Offline FHIR R4/R5 compilation, structural validation, scoped terminology
  checks, YAML policy evaluation, conservative privacy projection and JSON CLI.
- Synthetic psoriasis/atopic dermatitis cases, shipped illustrative policies,
  documentation, offline benchmark and cross-platform automated checks.

### Corrected before tagging

- Psoriasis sample medication corrected to secukinumab RxNorm `1599788`, with
  a labelled adult maintenance example of 300 mg every 28 days; bundles regenerated.
- Only active, confirmed diagnoses qualify. Refuted, entered-in-error, unconfirmed,
  provisional, missing or conflicting verification evidence cannot establish readiness.
- MedicationRequest `doNotPerform: true` blocks readiness. Non-boolean flag values
  are invalid rather than silently coerced by the FHIR model library.
- Structurally valid unrelated chart records are ignored with warnings; malformed
  FHIR, unresolved references, mixed patients and ambiguous orders remain errors.
- Policies explicitly accept ICD-10-CM or SNOMED CT alternatives. Diagnosis syntax
  validation no longer imposes a hard-coded concept allowlist; existence is unverified.
- Trial rules support optional completion-age limits. A shortage of distinct trial
  records consistently yields insufficient data; sufficient explicit nonqualifying
  records still yield not ready.
- R5 benchmark uses R5 fixtures and aborts on invalid results.
- Wheels include both illustrative policies and normalized synthetic cases, with
  a quickstart that needs no repository checkout.
- Fork-based contributor instructions, private security reporting and citation metadata.

This is an experimental preparation/review release. It does not provide payer
authorization, full terminology verification, PAS/DTR conformance, TB lab
interpretation or automatic HIPAA Safe Harbor certification.
