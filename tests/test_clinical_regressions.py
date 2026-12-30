# SPDX-License-Identifier: Apache-2.0
"""Synthetic chart regressions: negative assertions never become positive evidence."""

import json
from copy import deepcopy
from datetime import date, timedelta
from uuid import NAMESPACE_URL, uuid5

import pytest
from pydantic import ValidationError

from fhir_derm_pa import (
    BundleBuilder,
    ClinicalCaseInput,
    PolicyEngine,
    SemanticValidator,
    anonymize_bundle,
)
from fhir_derm_pa.builder import coding
from fhir_derm_pa.terminology import CONDITION_VERIFICATION, ICD10, LOINC, SNOMED, UCUM

from .conftest import resource
from .test_step_therapy import changed, single


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize(
    "status",
    [
        "refuted",
        "entered-in-error",
        "unconfirmed",
        "provisional",
        "differential",
        "missing",
        "wrong-system",
        "conflicting",
    ],
)
def test_nonconfirmed_imported_diagnosis_never_ready(case, engine, version, status):
    bundle = BundleBuilder(version).build(case)
    condition = resource(bundle, "Condition")
    if status == "missing":
        condition.pop("verificationStatus")
    elif status == "wrong-system":
        condition["verificationStatus"] = coding("urn:synthetic:wrong", "confirmed")
    elif status == "conflicting":
        condition["verificationStatus"]["coding"].append(
            {"system": CONDITION_VERIFICATION, "code": "refuted"}
        )
    else:
        condition["verificationStatus"] = coding(CONDITION_VERIFICATION, status)
        if status == "entered-in-error":
            if version == "R4":
                condition.pop("clinicalStatus")
            else:
                condition["clinicalStatus"]["coding"][0]["code"] = "unknown"
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "insufficient_data"
    assert any(i.code == "evidence-ignored" for i in verdict.diagnostics)


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize("status", ["refuted", "entered-in-error", "provisional"])
def test_negative_normalized_diagnoses_round_trip(case_data, engine, version, status):
    case_data["diagnoses"][0]["verification_status"] = status
    case = changed(case_data)
    assert engine.evaluate(case).status == "insufficient_data"
    bundle = BundleBuilder(version).build(case)
    assert engine.evaluate_bundle(bundle, SemanticValidator(version)).status == "insufficient_data"
    exported = anonymize_bundle(bundle, version)
    assert resource(exported, "Condition")["verificationStatus"]["coding"][0]["code"] == status


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize("prohibited", [True, False])
def test_prohibited_order(case, engine, version, prohibited):
    bundle = BundleBuilder(version).build(case)
    resource(bundle, "MedicationRequest")["doNotPerform"] = prohibited
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == ("invalid" if prohibited else "ready")
    assert any(i.code == "request-prohibited" for i in verdict.diagnostics) == prohibited


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize("value", [1, 0, "true", "false"])
def test_nonboolean_prohibition_flags_cannot_be_coerced_to_ready(case, engine, version, value):
    bundle = BundleBuilder(version).build(case)
    resource(bundle, "MedicationRequest")["doNotPerform"] = value
    assert engine.evaluate_bundle(bundle, SemanticValidator(version)).status == "invalid"


def add_resource(bundle, label, value):
    bundle["entry"].append(
        {
            "fullUrl": "urn:uuid:" + str(uuid5(NAMESPACE_URL, label)),
            "resource": {**value, "id": label},
        }
    )


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_normal_chart_and_unreviewed_lab_are_ignored(case, engine, version):
    bundle = BundleBuilder(version).build(case)
    subject = deepcopy(resource(bundle, "Condition")["subject"])
    condition = deepcopy(resource(bundle, "Condition"))
    condition["code"] = coding(ICD10, "I10")
    add_resource(bundle, "hypertension", condition)
    add_resource(
        bundle,
        "weight",
        {
            "resourceType": "Observation",
            "status": "final",
            "subject": subject,
            "code": coding(LOINC, "29463-7"),
            "effectiveDateTime": "2026-01-01",
            "valueQuantity": {"value": 75.0, "system": UCUM, "code": "kg", "unit": "kg"},
        },
    )
    # A deliberately local lab code, with no asserted clinical LOINC equivalence.
    add_resource(
        bundle,
        "unreviewed-lab",
        {
            "resourceType": "Observation",
            "status": "final",
            "subject": subject,
            "code": coding("urn:synthetic:lab", "test-tb"),
            "valueString": "synthetic result",
        },
    )
    medication = deepcopy(resource(bundle, "MedicationStatement"))
    medication.pop("extension")
    medication["status"] = "active" if version == "R4" else "recorded"
    medication["effectivePeriod"] = {"start": "2020-01-01"}
    add_resource(bundle, "ongoing-medication", medication)
    add_resource(bundle, "practitioner", {"resourceType": "Practitioner"})
    original = deepcopy(bundle)
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "ready"
    assert sum(i.code == "evidence-ignored" for i in verdict.diagnostics) == 5
    assert bundle == original
    projected = anonymize_bundle(bundle, version)
    assert (
        len(projected["entry"]) == len(BundleBuilder(version).build(case)["entry"]) + 1
    )  # hypertension retained as a coded fact


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_ignored_resources_still_need_valid_fhir_and_references(case, version):
    bundle = BundleBuilder(version).build(case)
    add_resource(bundle, "practitioner", {"resourceType": "Practitioner", "active": "invalid"})
    assert not SemanticValidator(version).validate(bundle).valid
    bundle["entry"].pop()
    obs = deepcopy(resource(bundle, "Observation"))
    obs["code"] = coding(LOINC, "29463-7")
    obs["subject"] = {"reference": "Patient/external"}
    add_resource(bundle, "weight", obs)
    assert not SemanticValidator(version).validate(bundle).valid


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize("name,code", [("psoriasis", "9014002"), ("atopic_derm", "24079001")])
def test_snomed_only_diagnoses(case_data, version, name, code):
    from fhir_derm_pa import load_example_case

    data = load_example_case(name).model_dump(mode="json")
    data["diagnoses"] = [{"system": SNOMED, "code": code}]
    bundle = BundleBuilder(version).build(changed(data))
    assert (
        PolicyEngine.builtin(name).evaluate_bundle(bundle, SemanticValidator(version)).status
        == "ready"
    )


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_policy_code_outside_old_allowlist(case_data, version):
    case_data["diagnoses"] = [{"system": ICD10, "code": "L40.1"}]
    engine = single({"kind": "diagnosis", "system": ICD10, "codes": ["L40.1"]})
    bundle = BundleBuilder(version).build(changed(case_data))
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "ready"
    assert any(i.code == "diagnosis-unverified" for i in verdict.diagnostics)


@pytest.mark.parametrize("age,status", [(29, "ready"), (30, "ready"), (31, "insufficient_data")])
def test_optional_trial_completion_age_boundary(case_data, age, status):
    end = date(2025, 2, 1) - timedelta(days=age)
    case_data["prior_trials"][0].update(
        start=(end - timedelta(days=45)).isoformat(), end=end.isoformat()
    )
    engine = single(
        {
            "kind": "trial",
            "therapy_class": "topical_corticosteroid",
            "max_age_days": 30,
            "min_days": 28,
        }
    )
    assert engine.evaluate(changed(case_data)).status == status


def test_ancient_trial_policy_opt_in(case_data, engine):
    case_data["prior_trials"][0].update(start="1999-01-01", end="1999-03-01")
    case = changed(case_data)
    assert engine.evaluate(case).status == "insufficient_data"
    no_age_limit = single(
        {"kind": "trial", "therapy_class": "topical_corticosteroid", "min_days": 28}
    )
    assert no_age_limit.evaluate(case).status == "ready"


@pytest.mark.parametrize(
    "count,duplicate,status",
    [
        (0, False, "insufficient_data"),
        (1, False, "insufficient_data"),
        (2, True, "insufficient_data"),
        (2, False, "ready"),
    ],
)
def test_consistent_missing_trial_count(case_data, count, duplicate, status):
    trial = case_data["prior_trials"][0]
    trials = [deepcopy(trial) for _ in range(count)]
    if count == 2 and not duplicate:
        trials[1]["rxnorm"] = "1234"  # Syntax-only synthetic concept assertion.
    engine = single({"kind": "trial", "therapy_class": "topical_corticosteroid", "min_count": 2})
    assert engine.evaluate(changed(case_data, prior_trials=trials)).status == status


@pytest.mark.parametrize("system,code", [(ICD10, "wrong"), (SNOMED, "abc"), (ICD10, "L40.")])
def test_invalid_diagnosis_syntax(case_data, system, code):
    case_data["diagnoses"] = [{"system": system, "code": code}]
    with pytest.raises(ValidationError):
        ClinicalCaseInput.model_validate_json(json.dumps(case_data))
    with pytest.raises(ValidationError):
        single({"kind": "diagnosis", "system": system, "codes": [code]})
