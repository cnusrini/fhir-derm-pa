# SPDX-License-Identifier: Apache-2.0
"""Conservative clinical projection for local review; no HIPAA certification claim."""

from typing import Any
from uuid import uuid4

from .builder import coding
from .exceptions import BundleValidationError
from .models import FHIRVersion
from .terminology import DIAGNOSES, LOCAL, RXNORM, UCUM
from .validator import SemanticValidator, concept


def anonymize_bundle(bundle: dict[str, Any], fhir_version: FHIRVersion = "R4") -> dict[str, Any]:
    """Export only recognized coded clinical fields under random, per-export IDs.

    Discard all dates (including birth year), identifiers, demographics, narratives,
    attachments, extensions, dosage, provenance and unknown fields. This intentionally
    loses evidence needed for readiness checks. No original-ID mapping is returned.
    Human review and an actual-knowledge assessment remain necessary for Safe Harbor.
    """
    validator = SemanticValidator(fhir_version)
    report = validator.validate(bundle)
    if not report.valid:
        raise BundleValidationError("Anonymization requires a valid supported readiness bundle")
    patient_id = str(uuid4())
    patient_ref = {"reference": "urn:uuid:" + patient_id}
    entries: list[dict[str, Any]] = [
        {
            "fullUrl": patient_ref["reference"],
            "resource": {"resourceType": "Patient", "id": patient_id},
        }
    ]
    for entry in bundle["entry"]:
        source = entry["resource"]
        kind = source["resourceType"]
        target: dict[str, Any] = {"resourceType": kind, "id": str(uuid4()), "subject": patient_ref}
        if kind == "Condition":
            target["clinicalStatus"] = coding(
                "http://terminology.hl7.org/CodeSystem/condition-clinical", "unknown"
            )
            target["code"] = {
                "coding": [
                    {"system": c["system"], "code": c["code"]}
                    for c in source["code"]["coding"]
                    if c.get("code") in DIAGNOSES.get(c.get("system", ""), set())
                ]
            }
        elif kind == "Observation":
            metric = validator.metric(source)
            assert metric is not None
            unit = "%" if metric == "BSA" else "{score}"
            target.update(
                {
                    "status": "final",
                    "code": coding(LOCAL, metric),
                    "valueQuantity": {
                        "value": source["valueQuantity"]["value"],
                        "system": UCUM,
                        "code": unit,
                        "unit": unit,
                    },
                }
            )
        elif kind in {"MedicationRequest", "MedicationStatement"}:
            rxnorm = next(c["code"] for c in concept(source)["coding"] if c["system"] == RXNORM)
            if fhir_version == "R4":
                target["medicationCodeableConcept"] = coding(RXNORM, rxnorm)
            else:
                target["medication"] = {"concept": coding(RXNORM, rxnorm)}
            if kind == "MedicationRequest":
                target.update({"status": "draft", "intent": "proposal"})
            else:
                target["status"] = "completed" if fhir_version == "R4" else "recorded"
        else:
            continue
        entries.append({"fullUrl": "urn:uuid:" + target["id"], "resource": target})
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}
