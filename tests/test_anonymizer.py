# SPDX-License-Identifier: Apache-2.0
"""A reconstruction allowlist drops identifiers even in nested narrative fields."""

import json
from copy import deepcopy

import pytest
from fhir.resources.bundle import Bundle as R5Bundle
from jsonschema import Draft6Validator

from fhir_derm_pa import BundleBuilder, BundleValidationError, anonymize_bundle
from fhir_derm_pa.validator import _r4_schema, references

from .conftest import resource


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_privacy_projection(case, version):
    bundle = BundleBuilder(version).build(case, "message", True)
    patient = resource(bundle, "Patient")
    patient.update(
        {
            "name": [{"family": "DO-NOT-RETAIN", "given": ["PRIVATE"]}],
            "birthDate": "1900-01-01",
            "address": [{"city": "PRIVATE-CITY"}],
            "identifier": [{"system": "urn:private", "value": "MRN-SECRET"}],
            "telecom": [{"system": "email", "value": "private@example.test"}],
            "text": {
                "status": "generated",
                "div": '<div xmlns="http://www.w3.org/1999/xhtml">PRIVATE</div>',
            },
            "photo": [{"contentType": "image/png", "data": "UFJJVkFURQ=="}],
            "extension": [
                {"url": "https://private.example/SECRET", "valueString": "HIDDEN-SECRET"}
            ],
        }
    )
    resource(bundle, "Condition")["code"]["coding"][0]["display"] = "PRIVATE-DISPLAY"
    source = deepcopy(bundle)
    result = anonymize_bundle(bundle, version)
    assert bundle == source
    text = json.dumps(result)
    for secret in [
        "PRIVATE",
        "DO-NOT-RETAIN",
        "SECRET",
        "1900-01-01",
        "2024-10-01",
        "2025-02-01",
        "identifier",
        "extension",
        "dosage",
        "birthDate",
    ]:
        assert secret not in text
    assert set(references(result)) <= {e["fullUrl"] for e in result["entry"]}
    assert result != anonymize_bundle(bundle, version)
    assert resource(result, "MedicationRequest")["intent"] == "proposal"
    if version == "R5":
        R5Bundle.model_validate(result)
    else:
        schema = {k: v for k, v in _r4_schema().items() if k != "oneOf"}
        schema["$ref"] = "#/definitions/Bundle"
        assert not list(Draft6Validator(schema).iter_errors(result))


def test_invalid_source():
    with pytest.raises(BundleValidationError):
        anonymize_bundle({})
