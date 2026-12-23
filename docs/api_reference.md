# API reference

Strict clinical inputs accept ISO date strings through `model_validate_json`.
When constructing models directly in Python, pass `datetime.date` objects.
Unknown fields, coercion of strings to numbers, non-finite values and invalid
clinical bounds are rejected. Python callers should handle `DermPAError` and
Pydantic `ValidationError`; do not log raw validation exceptions from real records.

::: fhir_derm_pa.models

::: fhir_derm_pa.builder.BundleBuilder

::: fhir_derm_pa.validator.SemanticValidator

::: fhir_derm_pa.validator.RxNormConcept

::: fhir_derm_pa.step_therapy.PolicyEngine

::: fhir_derm_pa.step_therapy.Policy

::: fhir_derm_pa.step_therapy.Rule

::: fhir_derm_pa.anonymizer.anonymize_bundle

::: fhir_derm_pa.exceptions
