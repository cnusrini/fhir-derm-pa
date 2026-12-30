# SPDX-License-Identifier: Apache-2.0
"""Malformed payloads, reference integrity, bindings and local catalog validation."""

from copy import deepcopy

import pytest

from fhir_derm_pa import BundleBuilder, RxNormConcept, SemanticValidator
from fhir_derm_pa.builder import coding
from fhir_derm_pa.terminology import EXT, LOCAL, LOINC, RXNORM

from .conftest import resource


def codes(bundle, version="R4", **kwargs):
    return {
        i.code
        for i in SemanticValidator(version, **kwargs).validate(bundle).issues
        if i.severity == "error"
    }


@pytest.mark.parametrize("value", [None, [], "text", {}, {"resourceType": "Patient"}])
def test_not_bundle(value):
    assert "structure" in codes(value)


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_structure(case, version):
    bundle = BundleBuilder(version).build(case)
    resource(bundle, "Observation")["status"] = 5
    assert "structure" in codes(bundle, version)


@pytest.mark.parametrize("entry", [None, {}, {"resource": {"resourceType": "Unknown"}}])
def test_bad_entry(bundle, entry):
    bundle["entry"].append(entry)
    assert codes(bundle)


@pytest.mark.parametrize("value", [None, 5, {}, "wrong"])
def test_bad_entries_container(bundle, value):
    bundle["entry"] = value
    assert "structure" in codes(bundle)


def test_missing_patient_and_request():
    assert {"patient-count", "request-count"} <= codes(
        {"resourceType": "Bundle", "type": "collection"}
    )


@pytest.mark.parametrize("kind", ["Patient", "MedicationRequest"])
def test_multiple_primary_resources(bundle, kind):
    entry = deepcopy(next(e for e in bundle["entry"] if e["resource"]["resourceType"] == kind))
    entry["fullUrl"] += "-second"
    bundle["entry"].append(entry)
    assert ("patient-count" if kind == "Patient" else "request-count") in codes(bundle)


def test_unresolved_reference(bundle):
    resource(bundle, "Condition")["subject"]["reference"] = "Patient/external"
    assert {"reference", "subject"} <= codes(bundle)


def test_reference_aliases(bundle):
    patient = resource(bundle, "Patient")
    resource(bundle, "Condition")["subject"]["reference"] = "Patient/" + patient["id"]
    assert not codes(bundle)


def test_wrong_subject(bundle):
    request_entry = next(
        e for e in bundle["entry"] if e["resource"]["resourceType"] == "MedicationRequest"
    )
    resource(bundle, "Condition")["subject"]["reference"] = request_entry["fullUrl"]
    assert "subject" in codes(bundle)


@pytest.mark.parametrize("missing", [False, True])
def test_full_urls(bundle, missing):
    if missing:
        del bundle["entry"][0]["fullUrl"]
    else:
        bundle["entry"][1]["fullUrl"] = bundle["entry"][0]["fullUrl"]
    assert "full-url" in codes(bundle)


def test_bundle_type(bundle):
    bundle["type"] = "searchset"
    assert "bundle-type" in codes(bundle)
    bundle["type"] = "message"
    assert "message-header" in codes(bundle)


@pytest.mark.parametrize(
    "system,code", [("http://nih.gov", "2590"), (RXNORM, "abc"), (RXNORM, "0")]
)
def test_rxnorm_system_and_format(bundle, system, code):
    resource(bundle, "MedicationRequest")["medicationCodeableConcept"] = coding(system, code)
    assert "rxnorm" in codes(bundle)


def test_medication_choice(bundle):
    resource(bundle, "MedicationRequest")["medicationReference"] = {
        "reference": bundle["entry"][0]["fullUrl"]
    }
    assert "medication-choice" in codes(bundle)


def test_medication_reference_only(bundle):
    request = resource(bundle, "MedicationRequest")
    del request["medicationCodeableConcept"]
    request["medicationReference"] = {"reference": bundle["entry"][0]["fullUrl"]}
    assert "rxnorm" in codes(bundle)


@pytest.mark.parametrize("status", ["cancelled", "entered-in-error", "draft"])
def test_inactive_request(bundle, status):
    resource(bundle, "MedicationRequest")["status"] = status
    assert "request-status" in codes(bundle)


def test_local_catalog(bundle):
    catalog = {
        "2590": RxNormConcept(True, "topical_corticosteroid"),
        "1599788": RxNormConcept(True),
    }
    assert not codes(bundle, rxnorm_catalog=catalog)
    catalog["2590"] = RxNormConcept(False)
    assert "rxnorm-active" in codes(bundle, rxnorm_catalog=catalog)
    assert "rxnorm-active" in codes(bundle, rxnorm_catalog={})
    catalog["2590"] = RxNormConcept(True, "wrong_class")
    assert "therapy-class" in codes(bundle, rxnorm_catalog=catalog)


@pytest.mark.parametrize(
    "key,value,expected",
    [
        ("trial-outcome", "approved", "trial"),
        ("duration-days", 999, "trial-duration"),
    ],
)
def test_bad_trial_extension(bundle, key, value, expected):
    ext = next(
        e for e in resource(bundle, "MedicationStatement")["extension"] if e["url"] == EXT + key
    )
    ext["valueInteger" if key == "duration-days" else "valueCode"] = value
    assert expected in codes(bundle)


def test_duplicate_extensions(bundle):
    trial = resource(bundle, "MedicationStatement")
    trial["extension"].append(deepcopy(trial["extension"][0]))
    assert "trial" in codes(bundle)


@pytest.mark.parametrize(
    "period",
    [
        {},
        {"start": "2024-10-01"},
        {"start": "2025-02-01", "end": "2024-01-01"},
        {"start": "2024", "end": "2025"},
    ],
)
def test_invalid_trial_dates(bundle, period):
    resource(bundle, "MedicationStatement")["effectivePeriod"] = period
    assert codes(bundle) & {"trial-dates", "trial-duration"}


def test_diagnosis(bundle):
    resource(bundle, "Condition")["code"] = coding("http://snomed.info", "9014002")
    assert "diagnosis" in codes(bundle)


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("code", "bad", "ucum"),
        ("system", "bad", "ucum"),
        ("unit", "bad", "ucum"),
        ("value", 101.0, "range"),
        ("value", -1.0, "range"),
        ("value", True, "structure"),
    ],
)
def test_quantities(bundle, field, value, expected):
    resource(bundle, "Observation")["valueQuantity"][field] = value
    assert expected in codes(bundle)


def test_missing_value(bundle):
    del resource(bundle, "Observation")["valueQuantity"]["value"]
    assert "range" in codes(bundle)


def test_iga_fraction(bundle):
    obs = resource(bundle, "Observation")
    obs["code"] = coding(LOCAL, "IGA")
    obs["valueQuantity"].update(value=1.5, code="{score}", unit="{score}")
    assert "range" in codes(bundle)


def test_unknown_or_conflicting_metric(bundle):
    obs = resource(bundle, "Observation")
    obs["code"] = coding(LOINC, "8277-6")  # Total area is not affected percentage.
    assert not codes(bundle)
    assert any(i.code == "evidence-ignored" for i in SemanticValidator().validate(bundle).issues)
    obs["code"] = {"coding": [{"system": LOCAL, "code": "BSA"}, {"system": LOCAL, "code": "PASI"}]}
    assert "metric" in codes(bundle)


def test_explicit_loinc_binding(bundle):
    obs = resource(bundle, "Observation")
    # Test-only code: an explicit configuration is an assertion by the caller.
    obs["code"] = coding(LOINC, "99999-9")
    assert not codes(bundle, loinc_bindings={"BSA": "99999-9"})


@pytest.mark.parametrize(
    "kwargs",
    [
        {"fhir_version": "R4B"},
        {"loinc_bindings": {"BAD": "123-4"}},
        {"loinc_bindings": {"BSA": "123-4", "PASI": "123-4"}},
        {"loinc_bindings": {"BSA": "abc"}},
    ],
)
def test_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        SemanticValidator(**kwargs)


def test_report(bundle):
    report = SemanticValidator().validate(bundle)
    assert report.as_dict()["valid"] is True
    assert {i.code for i in report.issues} == {
        "rxnorm-unverified",
        "local-severity",
        "diagnosis-unverified",
    }


def test_r5_unrelated_resource(case):
    bundle = BundleBuilder("R5").build(case)
    bundle["entry"].append(
        {"fullUrl": "urn:uuid:extra", "resource": {"resourceType": "Practitioner", "id": "extra"}}
    )
    assert not codes(bundle, "R5")
    assert any(
        i.code == "evidence-ignored" for i in SemanticValidator("R5").validate(bundle).issues
    )


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_malformed_nested_fields_never_crash(case, version):
    bundle = BundleBuilder(version).build(case)
    paths = []

    def walk(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if isinstance(child, (dict, list)) or key in {"resourceType", "start", "end"}:
                    paths.append([*path, key])
                walk(child, [*path, key])
        elif isinstance(value, list):
            for index, child in enumerate(value):
                paths.append([*path, index])
                walk(child, [*path, index])

    walk(bundle, [])
    for path in paths:
        for replacement in [None, [], {}, True, 123, "invalid"]:
            mutated = deepcopy(bundle)
            parent = mutated
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = replacement
            report = SemanticValidator(version).validate(mutated)
            assert isinstance(report.valid, bool)


def test_nested_unknown_r5_resource(case):
    bundle = BundleBuilder("R5").build(case)
    resource(bundle, "Patient")["contained"] = [{"resourceType": "Nonexistent"}]
    assert "structure" in codes(bundle, "R5")
