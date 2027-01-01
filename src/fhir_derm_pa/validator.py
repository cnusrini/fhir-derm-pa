# SPDX-License-Identifier: Apache-2.0
"""Offline structural checks plus narrowly scoped, explicit terminology bindings."""

import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from importlib import resources
from typing import Any, cast

from fhir.resources import get_fhir_model_class
from fhir.resources.bundle import Bundle as R5Bundle
from fhir.resources.resource import Resource as R5Resource
from jsonschema import Draft6Validator
from pydantic import ValidationError

from .models import REASON_OUTCOMES, FHIRVersion, ValidationIssue, ValidationReport
from .terminology import (
    CONDITION_CLINICAL,
    CONDITION_VERIFICATION,
    EXT,
    LIMITS,
    LOCAL,
    LOINC,
    RXNORM,
    UCUM,
    diagnosis_code_valid,
)

SUPPORTED = {
    "Patient",
    "Condition",
    "Observation",
    "MedicationStatement",
    "MedicationRequest",
    "Claim",
    "Coverage",
    "Organization",
    "MessageHeader",
}


@dataclass(frozen=True)
class RxNormConcept:
    """Caller-supplied local concept metadata; no online lookup is performed."""

    active: bool
    therapy_class: str | None = None


@lru_cache(maxsize=1)
def _r4_schema() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads(
            resources.files("fhir_derm_pa")
            .joinpath("schemas/r4.schema.json")
            .read_text(encoding="utf-8")
        ),
    )


@lru_cache(maxsize=512)
def _known_resource(kind: str, version: FHIRVersion) -> bool:
    if version == "R4":
        definition = _r4_schema()["definitions"].get(kind, {})
        return bool(definition.get("properties", {}).get("resourceType", {}).get("const") == kind)
    try:
        return issubclass(get_fhir_model_class(kind), R5Resource)
    except ValueError:
        return False


def _contains_null(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_null(v) for v in value.values())
    if isinstance(value, list):
        return any(_contains_null(v) for v in value)
    return value is None


def references(value: Any) -> Iterator[str]:
    """Yield literal FHIR reference targets recursively."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "reference" and isinstance(child, str):
                yield child
            else:
                yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)


def concept(resource: dict[str, Any]) -> dict[str, Any]:
    """Read an R4 CodeableConcept or R5 CodeableReference medication."""
    value = resource.get(
        "medicationCodeableConcept", resource.get("medication", {}).get("concept", {})
    )
    return dict(value)


def extensions(resource: dict[str, Any]) -> dict[str, Any]:
    """Read only this library's documented trial extensions."""
    return {
        e["url"][len(EXT) :]: e.get("valueCode", e.get("valueInteger"))
        for e in resource.get("extension", [])
        if e.get("url", "").startswith(EXT)
    }


def eligible_condition(resource: dict[str, Any]) -> bool:
    """Require unambiguous canonical active and confirmed status assertions."""

    def codes(field: str, system: str) -> set[str]:
        return {
            c.get("code", "")
            for c in resource.get(field, {}).get("coding", [])
            if c.get("system") == system
        }

    return codes("clinicalStatus", CONDITION_CLINICAL) == {"active"} and codes(
        "verificationStatus", CONDITION_VERIFICATION
    ) == {"confirmed"}


def trial_candidate(resource: dict[str, Any]) -> bool:
    """Recognize explicitly marked treatment or non-use evidence, not ongoing medications."""
    return resource.get("status") in {"completed", "recorded", "not-taken", "unknown"} and any(
        e.get("url")
        in {
            EXT + key
            for key in ("therapy-class", "trial-outcome", "duration-days", "discontinuation-reason")
        }
        for e in resource.get("extension", [])
    )


class SemanticValidator:
    """Validate a closed, one-patient readiness bundle.

    R4 uses the bundled HL7 4.0.1 JSON Schema. R5 uses fhir.resources.
    This is not an implementation-guide, FHIRPath, or complete ontology validator.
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
        self.catalog = rxnorm_catalog
        self.loinc_bindings = dict(loinc_bindings or {})
        if any(m not in LIMITS for m in self.loinc_bindings):
            raise ValueError("Unknown metric in LOINC bindings")
        if len(set(self.loinc_bindings.values())) != len(self.loinc_bindings):
            raise ValueError("LOINC bindings must be one-to-one")
        if any(not re.fullmatch(r"\d{1,8}-\d", c) for c in self.loinc_bindings.values()):
            raise ValueError("Invalid LOINC code format")

    def metric(self, resource: dict[str, Any]) -> str | None:
        """Resolve only an explicit local code or a configured LOINC binding."""
        found: set[str] = set()
        for item in resource.get("code", {}).get("coding", []):
            if item.get("system") == LOCAL and item.get("code") in LIMITS:
                found.add(item["code"])
            if item.get("system") == LOINC:
                found.update(m for m, c in self.loinc_bindings.items() if c == item.get("code"))
        return next(iter(found)) if len(found) == 1 else None

    def severity_candidate(self, resource: dict[str, Any]) -> bool:
        """Recognize owned severity codes, including malformed/conflicting assertions."""
        return any(
            c.get("system") == LOCAL
            or (c.get("system") == LOINC and c.get("code") in self.loinc_bindings.values())
            for c in resource.get("code", {}).get("coding", [])
        )

    def validate(self, bundle: Any) -> ValidationReport:
        """Return diagnostics without mutating input or querying a server."""
        report = ValidationReport(fhir_version=self.fhir_version)

        def issue(code: str, path: str, message: str, warning: bool = False) -> None:
            report.issues.append(
                ValidationIssue(
                    severity="warning" if warning else "error",
                    code=code,
                    path=path,
                    message=message,
                )
            )

        if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
            issue("structure", "$", "Expected a FHIR Bundle object")
            return report
        # This readiness subset omits absent fields rather than allowing explicit
        # nulls (FHIR primitive-extension placeholder arrays are outside scope).
        if _contains_null(bundle) or not isinstance(bundle.get("entry", []), list):
            issue("structure", "entry", "Null values and non-array entries are unsupported")
            return report
        for entry in bundle.get("entry", []):
            resource = entry.get("resource") if isinstance(entry, dict) else None
            if (
                not isinstance(resource, dict)
                or not isinstance(resource.get("resourceType"), str)
                or not _known_resource(resource["resourceType"], self.fhir_version)
            ):
                issue("resource", "entry", "Missing or unsupported resource type")
        if not report.valid:
            return report
        if self.fhir_version == "R5":
            try:
                R5Bundle.model_validate(bundle)
            except ValidationError as exc:
                for pydantic_error in exc.errors(include_input=False):
                    issue(
                        "structure",
                        ".".join(str(x) for x in pydantic_error["loc"]),
                        "Invalid FHIR R5 field: " + pydantic_error["type"],
                    )
            except (KeyError, TypeError, ValueError):
                issue("structure", "entry", "Invalid nested FHIR R5 resource")
        else:
            schema = dict(_r4_schema())
            # HL7's generated JSON Schema omits type:object on complex types.
            # Tighten these definitions in memory; the bundled source is unchanged.
            schema["definitions"] = {
                name: {**definition, "type": "object"}
                if "properties" in definition and "type" not in definition
                else definition
                for name, definition in schema["definitions"].items()
            }
            # Validate entry envelopes separately from resources to avoid ResourceList's
            # expensive and opaque oneOf over all FHIR resource types.
            envelope = (
                {
                    **bundle,
                    "entry": [
                        {k: v for k, v in entry.items() if k != "resource"}
                        if isinstance(entry, dict)
                        else entry
                        for entry in bundle.get("entry", [])
                    ],
                }
                if isinstance(bundle.get("entry", []), list)
                else bundle
            )
            envelope_schema = {k: v for k, v in schema.items() if k != "oneOf"}
            envelope_schema["$ref"] = "#/definitions/Bundle"
            validator = Draft6Validator(envelope_schema)
            for error in validator.iter_errors(envelope):
                issue(
                    "structure",
                    ".".join(str(x) for x in error.absolute_path),
                    "Invalid FHIR R4 field: " + str(error.validator),
                )
            if isinstance(bundle.get("entry", []), list):
                for i, entry in enumerate(bundle.get("entry", [])):
                    resource = entry["resource"]
                    resource_schema = {k: v for k, v in schema.items() if k != "oneOf"}
                    resource_schema["$ref"] = "#/definitions/" + resource["resourceType"]
                    for error in Draft6Validator(resource_schema).iter_errors(resource):
                        issue(
                            "structure",
                            f"entry.{i}.resource." + ".".join(str(x) for x in error.absolute_path),
                            "Invalid FHIR R4 field: " + str(error.validator),
                        )
        if not report.valid:
            return report
        entries = bundle.get("entry", [])
        rs = [e.get("resource", {}) for e in entries]
        if bundle.get("type") not in ("collection", "message"):
            issue("bundle-type", "type", "Expected collection or message")
        if bundle.get("type") == "message" and (
            not rs or rs[0].get("resourceType") != "MessageHeader"
        ):
            issue("message-header", "entry.0", "Message bundles require MessageHeader first")
        patients = [r for r in rs if r.get("resourceType") == "Patient"]
        if len(patients) != 1:
            issue("patient-count", "entry", "Exactly one Patient is required")
        requests = [r for r in rs if r.get("resourceType") == "MedicationRequest"]
        if len(requests) != 1:
            issue("request-count", "entry", "Exactly one MedicationRequest is required")
        urls = [e.get("fullUrl") for e in entries]
        if any(not u for u in urls) or len(set(urls)) != len(urls):
            issue("full-url", "entry", "Each entry needs a unique fullUrl")
        targets = {e.get("fullUrl"): e.get("resource", {}) for e in entries}
        for r in rs:
            if r.get("id"):
                targets[r["resourceType"] + "/" + r["id"]] = r
        for reference in references(bundle):
            if reference not in targets:
                issue("reference", "entry", "Unresolved or external reference")
        for i, r in enumerate(rs):
            path = f"entry.{i}.resource"
            kind = r["resourceType"]
            if kind not in SUPPORTED:
                issue(
                    "evidence-ignored", path, "Resource is outside readiness evidence scope", True
                )
            if any("url" not in e for e in r.get("extension", [])):
                issue("structure", path + ".extension", "Extensions require a URL")
            if kind in {"Condition", "Observation", "MedicationStatement", "MedicationRequest"}:
                subject = targets.get(r.get("subject", {}).get("reference"))
                if not subject or subject.get("resourceType") != "Patient":
                    issue(
                        "subject", path + ".subject", "Subject must resolve to the bundled Patient"
                    )
            if kind in {"MedicationRequest", "MedicationStatement"}:
                if kind == "MedicationStatement" and not trial_candidate(r):
                    issue(
                        "evidence-ignored",
                        path,
                        "Medication record is outside documented step-therapy history",
                        True,
                    )
                    continue
                medication_fields = (
                    {"medicationCodeableConcept", "medicationReference"}
                    if self.fhir_version == "R4"
                    else {"medication"}
                )
                if len(medication_fields & r.keys()) != 1:
                    issue(
                        "medication-choice",
                        path,
                        "Exactly one medication representation is required",
                    )
                if kind == "MedicationRequest" and (
                    r.get("status") != "active" or r.get("intent") != "order"
                ):
                    issue("request-status", path, "Readiness requires an active medication order")
                if kind == "MedicationRequest" and r.get("doNotPerform", False) is not False:
                    issue(
                        "request-prohibited",
                        path,
                        "Readiness requires doNotPerform to be absent or boolean false",
                    )
                codes = concept(r).get("coding", [])
                rx_codes = [
                    c["code"]
                    for c in codes
                    if c.get("system") == RXNORM
                    and re.fullmatch(r"[1-9][0-9]{0,9}", c.get("code", ""))
                ]
                if len(rx_codes) != 1:
                    issue("rxnorm", path, "Exactly one canonical RxNorm code is required")
                elif self.catalog is not None:
                    metadata = self.catalog.get(rx_codes[0])
                    if metadata is None or not metadata.active:
                        issue("rxnorm-active", path, "Concept missing or inactive in local catalog")
                    elif (
                        kind == "MedicationStatement"
                        and metadata.therapy_class
                        and extensions(r).get("therapy-class") != metadata.therapy_class
                    ):
                        issue("therapy-class", path, "Trial class conflicts with local catalog")
                if kind == "MedicationStatement":
                    ext = extensions(r)
                    if self.fhir_version == "R5" and r["status"] != "recorded":
                        issue(
                            "trial-status",
                            path,
                            "R5 step-therapy statements require recorded status",
                        )
                    if not isinstance(ext.get("therapy-class"), str) or not re.fullmatch(
                        r"[a-z][a-z0-9_-]{0,63}", ext.get("therapy-class", "")
                    ):
                        issue("trial", path, "Explicit trials require a valid therapy class")
                    custom_urls = [
                        e["url"] for e in r.get("extension", []) if e.get("url", "").startswith(EXT)
                    ]
                    if len(set(custom_urls)) != len(custom_urls):
                        issue("trial", path, "Duplicate trial extensions")
                    if ext.get("trial-outcome", "unknown") not in {
                        "failure",
                        "intolerance",
                        "success",
                        "unknown",
                    }:
                        issue("trial", path, "Unsupported trial outcome")
                    reason = ext.get("discontinuation-reason")
                    outcome = ext.get("trial-outcome", "unknown")
                    if reason is not None and reason not in REASON_OUTCOMES:
                        issue("trial-reason", path, "Unsupported coded discontinuation reason")
                    elif reason is not None and outcome not in {"unknown", REASON_OUTCOMES[reason]}:
                        issue("trial-reason", path, "Discontinuation reason conflicts with outcome")
                    elif reason is None and outcome in {"failure", "intolerance"}:
                        issue(
                            "legacy-trial-outcome",
                            path,
                            "Legacy coded outcome supplies the equivalent discontinuation reason",
                            True,
                        )
                    if r["status"] in {"not-taken", "unknown"} and (
                        reason in {"failed", "not_tolerated"}
                        or outcome in {"failure", "intolerance", "success"}
                    ):
                        issue(
                            "trial-reason",
                            path,
                            "Non-use status conflicts with an actual treatment outcome",
                        )
                    period = r.get("effectivePeriod", {})
                    if reason == "never_dispensed" and period:
                        issue(
                            "trial-reason",
                            path,
                            "Never-dispensed medication cannot have exposure dates",
                        )
                    if (
                        not period
                        and reason in {None, "contraindicated", "never_dispensed"}
                        and outcome == "unknown"
                    ):
                        if "duration-days" in ext:
                            issue(
                                "trial-duration", path, "Exposure duration requires exposure dates"
                            )
                        if (
                            self.fhir_version == "R4"
                            and reason in {"contraindicated", "never_dispensed"}
                            and r["status"] != "not-taken"
                        ):
                            issue(
                                "trial-reason",
                                path,
                                "Non-use without exposure requires not-taken status in R4",
                            )
                    else:
                        try:
                            start, end = (
                                date.fromisoformat(period["start"]),
                                date.fromisoformat(period["end"]),
                            )
                            days = (end - start).days
                            duration = ext.get("duration-days", days)
                            if days < 0 or type(duration) is not int or duration != days:
                                issue(
                                    "trial-duration",
                                    path,
                                    "Duration disagrees with ordered start/end dates",
                                )
                        except (KeyError, ValueError, TypeError):
                            issue(
                                "trial-dates",
                                path,
                                "Treatment exposure requires full start/end dates",
                            )
            if kind == "Condition":
                codes = r.get("code", {}).get("coding", [])
                if not any(
                    diagnosis_code_valid(c.get("system", ""), c.get("code", "")) for c in codes
                ):
                    issue(
                        "diagnosis",
                        path,
                        "Diagnosis requires canonical SNOMED CT or ICD-10-CM code syntax",
                    )
                else:
                    issue(
                        "diagnosis-unverified",
                        path,
                        "Diagnosis syntax checked; concept existence not verified",
                        True,
                    )
                if not eligible_condition(r):
                    issue(
                        "evidence-ignored",
                        path,
                        "Diagnosis is not explicitly active and confirmed",
                        True,
                    )
            if kind == "Observation":
                if not self.severity_candidate(r):
                    issue(
                        "evidence-ignored",
                        path,
                        "Observation is outside configured severity bindings",
                        True,
                    )
                    continue
                metric = self.metric(r)
                quantity = r.get("valueQuantity", {})
                value = quantity.get("value")
                if metric is None:
                    issue("metric", path, "Unrecognized or conflicting severity coding")
                    continue
                unit = "%" if metric == "BSA" else "{score}"
                if (
                    quantity.get("system") != UCUM
                    or quantity.get("code") != unit
                    or quantity.get("unit", unit) != unit
                ):
                    issue("ucum", path, "Incorrect UCUM system or severity unit")
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not 0 <= value <= LIMITS[metric]
                    or (metric == "IGA" and value != int(value))
                ):
                    issue("range", path, "Severity value is outside the supported scale")
        if self.catalog is None:
            issue(
                "rxnorm-unverified",
                "entry",
                "RxNorm syntax checked; concept existence and active status not verified",
                True,
            )
        if any(
            r["resourceType"] == "Observation"
            and any(c.get("system") == LOCAL for c in r.get("code", {}).get("coding", []))
            for r in rs
        ):
            issue(
                "local-severity",
                "entry",
                "Local severity codes used; no verified LOINC equivalence is asserted",
                True,
            )
        return report
