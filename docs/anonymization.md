# Conservative privacy projection

`anonymize_bundle` is a **local review helper**, not an automatic HIPAA Safe Harbor
compliance determination. [HHS guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)
requires removing specified identifiers and considering actual knowledge of
re-identification risk. Identifiers may occur in structured fields and free text.

The helper validates a supported source bundle and reconstructs an allowlist of
coded clinical fields. It never recursively copies arbitrary fields or text.

- Replaces IDs with fresh random UUIDs per export and rewrites internal subjects.
- Drops names, all demographics, all dates (including birth year and age clues),
  addresses, contact details, identifiers, narratives, attachments and extensions.
- Drops dosage, policy outcomes/classes/durations, original URLs, provenance,
  Claim/Coverage/Organization stubs and unknown content.
- Retains only recognized diagnosis codes, local severity metric codes and bounded
  numeric quantities, and numeric RxNorm codes under their canonical systems.
- Changes MedicationRequest to a draft proposal and Condition status to unknown
  to avoid representing the export as a live order or asserting clinical activity.

```python
from fhir_derm_pa import anonymize_bundle

# source is a supported one-patient R4 readiness bundle.
# review_copy = anonymize_bundle(source, "R4")
```

The source is unchanged. No re-identification mapping or source-ID hash is
returned. There is no fixed secret and no cross-export linkage by design.
These omissions deliberately destroy dated evidence: a privacy export is not a
readiness-preserving round trip. Re-evaluating it produces an invalid verdict.
It must not be submitted as an authorization request.

Coded clinical patterns and rare combinations can still be identifying. The
software cannot make the required actual-knowledge assessment. Review any export
before sharing; use only invented records in public fixtures and reports.
The HL7® FHIR® resource structure alone does not imply privacy compliance.

On development main, discontinuation notes and local reason extensions are also
dropped. R4 non-use status is retained rather than relabelled as completed.
R5 `recorded` is not proof of medication exposure. This lossy export must not be
used as a complete step-therapy history or readiness-preserving audit copy.
