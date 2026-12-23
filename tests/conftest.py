# SPDX-License-Identifier: Apache-2.0
"""All clinical data is invented; tests prohibit socket connections."""

import json
import socket
from pathlib import Path

import pytest

from fhir_derm_pa import BundleBuilder, ClinicalCaseInput, PolicyEngine

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Tests must remain offline")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


@pytest.fixture
def case_data():
    return json.loads((ROOT / "data/sample/synthetic_psoriasis_case.json").read_text())


@pytest.fixture
def case(case_data):
    return ClinicalCaseInput.model_validate_json(json.dumps(case_data))


@pytest.fixture
def bundle(case):
    return BundleBuilder().build(case)


@pytest.fixture
def engine():
    return PolicyEngine.from_yaml(ROOT / "policies/psoriasis_il17_il23_step_therapy.yaml")


def resource(bundle, kind):
    return next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == kind)
