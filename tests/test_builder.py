# SPDX-License-Identifier: Apache-2.0
"""Both FHIR releases, bundle modes, stubs, repeatability and references."""

import json
from datetime import date

import pytest

from fhir_derm_pa import BundleBuilder, BundleValidationError, ClinicalCaseInput, SemanticValidator
from fhir_derm_pa.models import DiagnosisEntry
from fhir_derm_pa.terminology import ICD10, SNOMED
from fhir_derm_pa.validator import references

from .conftest import ROOT, resource


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize("mode", ["collection", "message"])
@pytest.mark.parametrize("stubs", [False, True])
def test_build_variants(case, version, mode, stubs):
    builder = BundleBuilder(version)
    case = case.model_copy(update={"birth_date": date(1990, 1, 1)})
    bundle = builder.build(case, mode, stubs)
    assert bundle == builder.build(case, mode, stubs)
    assert resource(bundle, "Patient")["birthDate"] == "1990-01-01"
    assert SemanticValidator(version).validate(bundle).valid
    assert set(references(bundle)) <= {e["fullUrl"] for e in bundle["entry"]}
    if mode == "message":
        assert bundle["entry"][0]["resource"]["resourceType"] == "MessageHeader"
    if stubs:
        assert "meta" not in resource(bundle, "Claim")  # No false PAS profile assertion.


def test_invalid_options(case):
    with pytest.raises(ValueError):
        BundleBuilder("R4B")
    with pytest.raises(ValueError):
        BundleBuilder().build(case, "transaction")


def test_bad_diagnosis(case):
    # Even callers bypassing Pydantic construction must not produce invalid codes.
    diagnosis = DiagnosisEntry.model_construct(system=ICD10, code="not-a-code")
    case = case.model_copy(update={"diagnoses": [diagnosis]})
    with pytest.raises(BundleValidationError):
        BundleBuilder().build(case)


def test_snomed(case_data):
    case_data["diagnoses"] = [{"system": SNOMED, "code": "9014002"}]
    assert BundleBuilder().build(ClinicalCaseInput.model_validate_json(json.dumps(case_data)))


@pytest.mark.parametrize("name", ["psoriasis", "atopic_derm"])
@pytest.mark.parametrize("version", ["R4", "R5"])
def test_committed_samples(name, version):
    suffix = "" if version == "R4" else "_r5"
    expected = json.loads((ROOT / f"data/sample/synthetic_{name}_bundle{suffix}.json").read_text())
    case = ClinicalCaseInput.model_validate_json(
        (ROOT / f"data/sample/synthetic_{name}_case.json").read_text()
    )
    assert expected == BundleBuilder(version).build(case)


def test_configured_bindings(case):
    from fhir_derm_pa.terminology import LOINC

    # A fake code tests caller configuration; no real LOINC equivalence is asserted.
    bundle = BundleBuilder(loinc_bindings={"BSA": "99999-9"}).build(case)
    assert resource(bundle, "Observation")["code"]["coding"][0]["system"] == LOINC
