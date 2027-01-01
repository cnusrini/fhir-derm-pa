# SPDX-License-Identifier: Apache-2.0
"""Deterministic linked collection and message bundles for R4 and R5."""

from collections.abc import Mapping
from typing import Any, Literal
from uuid import NAMESPACE_URL, uuid5

from .exceptions import BundleValidationError
from .models import ClinicalCaseInput, FHIRVersion
from .terminology import CONDITION_VERIFICATION, EXT, LOCAL, LOINC, RXNORM, UCUM
from .validator import RxNormConcept, SemanticValidator


def coding(system: str, code: str) -> dict[str, Any]:
    """Create a FHIR CodeableConcept without untrusted display text."""
    return {"coding": [{"system": system, "code": code}]}


class BundleBuilder:
    """Compile normalized facts; output IDs are stable for identical patient IDs.

    Identifiers must already be synthetic or appropriately assigned. UUID5 IDs
    provide reproducibility, not de-identification. PAS stubs are illustrative.
    """

    def __init__(
        self,
        fhir_version: FHIRVersion = "R4",
        rxnorm_catalog: Mapping[str, RxNormConcept] | None = None,
        loinc_bindings: Mapping[str, str] | None = None,
    ) -> None:
        if fhir_version not in ("R4", "R5"):
            raise ValueError("Supported FHIR versions: R4, R5")
        self.fhir_version = fhir_version
        self.validator = SemanticValidator(fhir_version, rxnorm_catalog, loinc_bindings)

    def build(
        self,
        case: ClinicalCaseInput,
        bundle_type: Literal["collection", "message"] = "collection",
        include_pas_stubs: bool = False,
    ) -> dict[str, Any]:
        """Build and validate a bundle, raising on invalid clinical semantics."""
        if bundle_type not in ("collection", "message"):
            raise ValueError("Supported bundle types: collection, message")
        entries: list[dict[str, Any]] = []

        def ref(label: str) -> dict[str, str]:
            return {
                "reference": "urn:uuid:" + str(uuid5(NAMESPACE_URL, case.patient_id + "/" + label))
            }

        def add(label: str, resource: dict[str, Any]) -> None:
            full_url = ref(label)["reference"]
            entries.append({"fullUrl": full_url, "resource": {**resource, "id": full_url[9:]}})

        patient: dict[str, Any] = {"resourceType": "Patient", "gender": case.gender}
        if case.birth_date:
            patient["birthDate"] = case.birth_date.isoformat()
        add("patient", patient)
        for i, diagnosis in enumerate(case.diagnoses):
            add(
                f"condition-{i}",
                {
                    "resourceType": "Condition",
                    "subject": ref("patient"),
                    **(
                        {}
                        if diagnosis.verification_status == "entered-in-error"
                        and self.fhir_version == "R4"
                        else {
                            "clinicalStatus": coding(
                                "http://terminology.hl7.org/CodeSystem/condition-clinical",
                                "unknown"
                                if diagnosis.verification_status == "entered-in-error"
                                else "active",
                            )
                        }
                    ),
                    "verificationStatus": coding(
                        CONDITION_VERIFICATION, diagnosis.verification_status
                    ),
                    "code": coding(diagnosis.system, diagnosis.code),
                },
            )
        for i, obs in enumerate(case.observations):
            unit = "%" if obs.metric == "BSA" else "{score}"
            add(
                f"observation-{i}",
                {
                    "resourceType": "Observation",
                    "status": "final",
                    "subject": ref("patient"),
                    "code": coding(LOINC, self.validator.loinc_bindings[obs.metric])
                    if obs.metric in self.validator.loinc_bindings
                    else coding(LOCAL, obs.metric),
                    "effectiveDateTime": obs.measured_on.isoformat(),
                    "valueQuantity": {
                        "value": obs.value,
                        "unit": unit,
                        "system": UCUM,
                        "code": unit,
                    },
                },
            )
        for i, trial in enumerate(case.prior_trials):
            medication: dict[str, Any] = coding(RXNORM, trial.rxnorm)
            statement: dict[str, Any] = {
                "resourceType": "MedicationStatement",
                "subject": ref("patient"),
                "status": "recorded"
                if self.fhir_version == "R5"
                else (
                    "completed"
                    if trial.start is not None
                    else "not-taken"
                    if trial.discontinuation_reason in {"contraindicated", "never_dispensed"}
                    else "unknown"
                ),
                "extension": [
                    {"url": EXT + "trial-outcome", "valueCode": trial.outcome},
                    {"url": EXT + "therapy-class", "valueCode": trial.therapy_class},
                ],
            }
            if trial.start is not None and trial.end is not None:
                statement["effectivePeriod"] = {
                    "start": trial.start.isoformat(),
                    "end": trial.end.isoformat(),
                }
                statement["extension"].append(
                    {"url": EXT + "duration-days", "valueInteger": trial.duration_days}
                )
            if trial.discontinuation_reason is not None:
                statement["extension"].append(
                    {
                        "url": EXT + "discontinuation-reason",
                        "valueCode": trial.discontinuation_reason,
                    }
                )
            if trial.documented_on is not None:
                statement["dateAsserted"] = trial.documented_on.isoformat()
            if trial.discontinuation_note is not None:
                statement["note"] = [{"text": trial.discontinuation_note}]
            if self.fhir_version == "R4":
                statement["medicationCodeableConcept"] = medication
            else:
                statement["medication"] = {"concept": medication}
            add(f"trial-{i}", statement)
        therapy = case.requested_therapy
        request: dict[str, Any] = {
            "resourceType": "MedicationRequest",
            "status": "active",
            "intent": "order",
            "subject": ref("patient"),
            "authoredOn": case.as_of.isoformat(),
            "dosageInstruction": [
                {
                    "timing": {
                        "repeat": {
                            "frequency": therapy.frequency,
                            "period": therapy.period_days,
                            "periodUnit": "d",
                        }
                    },
                    "doseAndRate": [
                        {
                            "doseQuantity": {
                                "value": therapy.dose,
                                "unit": therapy.unit,
                                "system": UCUM,
                                "code": therapy.unit,
                            }
                        }
                    ],
                }
            ],
        }
        if self.fhir_version == "R4":
            request["medicationCodeableConcept"] = coding(RXNORM, therapy.rxnorm)
        else:
            request["medication"] = {"concept": coding(RXNORM, therapy.rxnorm)}
        add("request", request)
        if include_pas_stubs:
            add("provider", {"resourceType": "Organization", "active": True})
            add("payer", {"resourceType": "Organization", "active": True})
            coverage: dict[str, Any] = {
                "resourceType": "Coverage",
                "status": "active",
                "beneficiary": ref("patient"),
            }
            coverage.update(
                {"payor": [ref("payer")]}
                if self.fhir_version == "R4"
                else {
                    "kind": "insurance",
                    "insurer": ref("payer"),
                }
            )
            add("coverage", coverage)
            claim: dict[str, Any] = {
                "resourceType": "Claim",
                "status": "active",
                "use": "preauthorization",
                "type": coding("http://terminology.hl7.org/CodeSystem/claim-type", "professional"),
                "patient": ref("patient"),
                "created": case.as_of.isoformat(),
                "provider": ref("provider"),
                "priority": coding(
                    "http://terminology.hl7.org/CodeSystem/processpriority", "normal"
                ),
                "insurance": [{"sequence": 1, "focal": True, "coverage": ref("coverage")}],
            }
            add("claim", claim)
        if bundle_type == "message":
            header: dict[str, Any] = {
                "resourceType": "MessageHeader",
                "eventCoding": {"system": LOCAL, "code": "readiness"},
                "source": {
                    "endpoint"
                    if self.fhir_version == "R4"
                    else "endpointUrl": "urn:fhir-derm-pa:offline"
                },
                "focus": [ref("request")],
            }
            add("header", header)
            entries.insert(0, entries.pop())
        bundle: dict[str, Any] = {
            "resourceType": "Bundle",
            "type": bundle_type,
            "entry": entries,
            "timestamp": case.as_of.isoformat() + "T00:00:00Z",
        }
        report = self.validator.validate(bundle)
        if not report.valid:
            raise BundleValidationError(report.model_dump_json())
        return bundle
