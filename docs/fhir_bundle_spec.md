# Supported FHIR bundles

The library targets the **HL7® FHIR® R4 4.0.1 and R5 5.0.0 base resources** below.
Choose the version explicitly; a Bundle does not declare its release automatically.
R4B is not silently substituted for R4.

| Resource | Emitted fields and links |
| --- | --- |
| Patient | Stable UUID ID, administrative gender, optional birth date |
| Condition | Active status, explicit verification status, diagnosis coding, patient subject |
| Observation | Final status, severity code, dated UCUM quantity, patient subject |
| MedicationStatement | Prior medication, effective period, trial extensions, subject |
| MedicationRequest | Active order, requested medication, authored date, structured dosage |
| MessageHeader | First message entry, local event, offline source, request focus |
| Coverage | Optional synthetic beneficiary and payer links |
| Claim | Optional preauthorization stub, patient, provider, priority, insurance |
| Organization | Optional minimal payer/provider stubs |

Collection bundles contain linked entries. Message bundles prepend MessageHeader.
Entry fullUrls are `urn:uuid:` references. The compiler uses UUID5 of patient ID and
resource label, so repeated compilation is reproducible. These IDs are **not**
anonymization; supply synthetic IDs for examples. The explicit case `as_of` date
sets the Bundle timestamp and MedicationRequest authored date.

R4 medications use `medicationCodeableConcept`; R5 uses `medication.concept`.
MedicationStatement uses `completed` in R4 and `recorded` in R5. R5 Coverage uses
`kind: insurance` and `insurer`; R4 uses `payor`. Dosages use a positive quantity
and a day-based timing repeat. No inference of therapeutic appropriateness occurs.

Trial extensions share the namespace
`https://cnusrini.github.io/fhir-derm-pa/StructureDefinition/`:

| Suffix | Value | Meaning |
| --- | --- | --- |
| trial-outcome | valueCode | failure, intolerance, success, unknown |
| therapy-class | valueCode | Caller-asserted class slug |
| duration-days | valueInteger | Elapsed end minus start days; omitted when there was no exposure |
| discontinuation-reason | valueCode | failed, not_tolerated, contraindicated, never_dispensed (development) |

These are local implementation extensions, not published HL7 profiles. PAS
Claim/Coverage stubs are illustrative base resources, carry no PAS `meta.profile`,
and lack the complete content and transaction requirements needed for submission.
No PAS/DTR conformance or payer acceptance is claimed.

R4 validation uses the bundled, unmodified
[HL7 JSON Schema](https://hl7.org/fhir/R4/downloads.html). R5 uses the
[`fhir.resources` models](https://pypi.org/project/fhir.resources/).
JSON Schema and generated models do not enforce every FHIRPath invariant, binding,
or implementation guide. Additional local checks cover supported bundle modes,
unique fullUrls, resolvable references, one patient/request, medication and score
bindings. Imported in-scope evidence must use full day dates. Normalization uses
final, amended or corrected severity observations; explicitly active, confirmed
conditions; and explicitly marked completed (R4) or recorded (R5) trials. R4
entered-in-error Conditions omit clinicalStatus; R5 retains its required status
as unknown. Neither is positive diagnosis evidence.

Unrelated structurally valid FHIR resources, unconfigured observations, non-policy
diagnoses and ongoing/unmarked medication records are ignored with warnings.
They still undergo structural and reference checks. An explicit trial with partial
metadata is invalid rather than silently treated as an unrelated medication.
Missing dates needed by selected evidence produce invalid. Multiple patients or
orders remain ambiguous errors; request `doNotPerform: true` blocks readiness.

## Discontinuation evidence on development main

Completed exposure has `effectivePeriod` and elapsed `duration-days`. A non-start
has neither. The builder emits R4 `not-taken` for contraindication/non-dispensing
without exposure, or `unknown` for undetermined history; R5 uses `recorded`, which
is a statement status rather than proof of administration. Optional `dateAsserted`
carries `documented_on`; an optional Annotation `note` carries detail without
changing the coded interpretation. Actual failed/intolerant outcomes cannot use
a non-use status. The local `discontinuation-reason` extension is preserved through
compilation and normalization. It is not a published HL7 profile binding.

Legacy coded outcomes have exact reason equivalents, with a warning on imported
legacy bundles. Conflicting codes or impossible exposure metadata are invalid.
