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
