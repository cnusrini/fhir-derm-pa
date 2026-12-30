# Offline terminology checks

A structurally valid HL7® FHIR® resource can still contain clinically mismatched
codes. This release implements explicit bindings, with visible limits.

| Terminology | Canonical system | v0.1 check |
| --- | --- | --- |
| RxNorm | `http://www.nlm.nih.gov/research/umls/rxnorm` | Numeric syntax; optional caller catalog |
| SNOMED CT | `http://snomed.info/sct` | Syntax; concept existence unverified |
| ICD-10-CM | `http://hl7.org/fhir/sid/icd-10-cm` | Syntax; concept existence unverified |
| LOINC | `http://loinc.org` | Explicit, caller-reviewed metric bindings only |
| UCUM | `http://unitsofmeasure.org` | Exact severity system and unit code |

Diagnosis codes use canonical SNOMED CT or ICD-10-CM systems and syntax checks.
There is no hard-coded concept allowlist: a policy can accept `L40.1`, for example.
Syntax is not concept existence, active status, dermatology membership or semantic
validation against a terminology release. `diagnosis-unverified` records that limit.
Policies author explicit code alternatives; there is no automatic crosswalk or
SNOMED subsumption. The sample policies include separate ICD-10-CM and SNOMED CT
nodes under `any`, rather than silently treating codes as interchangeable.

Default severity coding uses the local system
`https://cnusrini.github.io/fhir-derm-pa/CodeSystem/severity` with literal PASI,
EASI, IGA and BSA codes. This avoids asserting an unverified LOINC equivalence.
For example, [LOINC 8277-6](https://loinc.org/8277-6/) describes total surface area
with square-meter units; it is not affected BSA percent. A questionnaire panel
also must not be substituted for an aggregate numerical severity score.

| Metric | Supported bounds | UCUM code |
| --- | --- | --- |
| PASI | 0–72 | `{score}` |
| EASI | 0–72 | `{score}` |
| IGA | Integers 0–4 | `{score}` |
| BSA | 0–100 | `%` |

Configure `loinc_bindings={metric: reviewed_code}` identically on `BundleBuilder`
and `SemanticValidator` to use your independently verified mappings. Only one
code per metric and one metric per code are permitted. Code syntax is checked;
the mapping's clinical correctness remains the caller's responsibility.

For active concept and class checking, supply an in-memory local catalog:

```python
from fhir_derm_pa import RxNormConcept, SemanticValidator

# Illustrative metadata, not a redistributed terminology snapshot.
catalog = {"2590": RxNormConcept(active=True, therapy_class="topical_corticosteroid")}
validator = SemanticValidator("R4", rxnorm_catalog=catalog)
```

All medication concepts in a bundle must exist and be active in that catalog.
A supplied class is checked against trial metadata. A missing catalog produces
`rxnorm-unverified` warnings, and local severity produces `local-severity` warnings.
`report.valid` means no errors; warnings do not imply confirmed terminology.
Parquet readers and direct `rx-arrow`/`derm-rx` adapters are planned for v0.2.0.

Sources: [HL7 terminology systems](https://hl7.org/fhir/R4/terminologies-systems.html),
[LOINC](https://loinc.org/), and the [FHIR model library](https://pypi.org/project/fhir.resources/).
