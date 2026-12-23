# Entirely invented examples

These records are hand-authored synthetic examples, not exports from a real EHR
or claims database and not actual Synthea output. Names, contact details and
real identifiers are absent. Dates, dosage values and outcome assertions were
chosen only to exercise code. Do not use them as prescribing instructions.

`*_case.json` contains the normalized input schema. `*_bundle.json` is generated
FHIR R4; `*_bundle_r5.json` is generated R5. Rebuild with
`python scripts/generate_samples.py` after installation. Outputs are byte-stable.
