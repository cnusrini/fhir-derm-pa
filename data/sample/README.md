# Entirely invented examples

These records are hand-authored synthetic examples, not exports from a real EHR
or claims database and not actual Synthea output. Names, contact details and
real identifiers are absent. Dates, dosage values and outcome assertions were
chosen only to exercise code. Do not use them as prescribing instructions.

`*_case.json` contains the normalized input schema. `*_bundle.json` is generated
FHIR R4; `*_bundle_r5.json` is generated R5. Rebuild with
`python scripts/generate_samples.py` after installation. Outputs are byte-stable.

The psoriasis request uses the secukinumab **ingredient** concept (RxNorm
`1599788`), not a brand/strength product code. Its 300 mg once per 28 days is an
adult maintenance-phase illustration, not a complete prescription. The labelled
subcutaneous loading schedule at weeks 0–4 is not represented by this simple
repeating dosage model. No route or complete regimen validation is claimed.

Verification sources: [NLM RxNorm secukinumab properties](https://rxnav.nlm.nih.gov/REST/rxcui/1599788/properties.json)
and [COSENTYX prescribing information](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=77c4b13e-7df3-42d4-81db-3d0cddb7f67a).
These sources establish the example's identity and maintenance context; runtime
validation remains offline and does not verify medication appropriateness.

`discontinuation_cases.json` contains the synthetic pharmacy cases A–E from
[issue #13](https://github.com/cnusrini/fhir-derm-pa/issues/13). Overlay each
`prior_trials` list on `load_example_case("psoriasis")` and apply `rule_options`
to the illustrative policy's `topical` rule. Expected states and finding codes
are included for reproducibility, with no real patient data. These configurations
demonstrate explicit policy exceptions; they are not validated payer policies.

The ingredient identities in these examples were checked with NLM RxNorm:
clobetasol `2590`, hydrocortisone `5492`, and tacrolimus `42316`. Therapy class and
actual formulation/route remain caller assertions; the library does not infer
that an ingredient was administered topically. No real contraindication diagnosis
or adverse effect is implied by these invented records.
