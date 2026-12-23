# SPDX-License-Identifier: Apache-2.0
"""Clinical bounds, strict input types and temporal consistency."""

import json
from datetime import date

import pytest
from pydantic import ValidationError

from fhir_derm_pa import ClinicalCaseInput, SeverityObservation


@pytest.mark.parametrize("metric,maximum", [("PASI", 72), ("EASI", 72), ("IGA", 4), ("BSA", 100)])
def test_score_bounds(metric, maximum):
    for score in [0.0, float(maximum)]:
        assert SeverityObservation(metric=metric, value=score, measured_on=date(2025, 1, 1))
    for score in [-1.0, float(maximum + 1), float("nan"), float("inf"), "3", True]:
        with pytest.raises(ValidationError):
            SeverityObservation(metric=metric, value=score, measured_on=date(2025, 1, 1))


def test_fractional_iga():
    with pytest.raises(ValidationError):
        SeverityObservation(metric="IGA", value=1.5, measured_on=date(2025, 1, 1))


@pytest.mark.parametrize(
    "change",
    [
        {"birth_date": "2026-01-01"},
        {"unexpected": 1},
        {"patient_id": "private/id"},
        {"gender": "invalid"},
        {"as_of": "not-a-date"},
    ],
)
def test_bad_case(case_data, change):
    case_data.update(change)
    with pytest.raises(ValidationError):
        ClinicalCaseInput.model_validate_json(json.dumps(case_data))


@pytest.mark.parametrize(
    "key,value",
    [
        ("end", "2024-01-01"),
        ("end", "2026-01-01"),
        ("rxnorm", "invalid"),
        ("therapy_class", ""),
        ("outcome", "approved"),
    ],
)
def test_bad_trial(case_data, key, value):
    case_data["prior_trials"][0][key] = value
    with pytest.raises(ValidationError):
        ClinicalCaseInput.model_validate_json(json.dumps(case_data))


def test_future_observation(case_data):
    case_data["observations"][0]["measured_on"] = "2026-01-01"
    with pytest.raises(ValidationError):
        ClinicalCaseInput.model_validate_json(json.dumps(case_data))


def test_trial_duration(case):
    assert case.prior_trials[0].duration_days == 45


@pytest.mark.parametrize("field,value", [("dose", 0), ("frequency", 0), ("period_days", 0)])
def test_bad_dosage(case_data, field, value):
    case_data["requested_therapy"][field] = value
    with pytest.raises(ValidationError):
        ClinicalCaseInput.model_validate_json(json.dumps(case_data))
