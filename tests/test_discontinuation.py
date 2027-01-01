# SPDX-License-Identifier: Apache-2.0
"""Issue #13: coded reasons, explicit exceptions and synthetic pharmacy cases A–E."""

import json
from copy import deepcopy
from datetime import date

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from fhir_derm_pa import (
    BundleBuilder,
    ClinicalCaseInput,
    Policy,
    PolicyEngine,
    PriorMedicationTrial,
    SemanticValidator,
    anonymize_bundle,
    load_example_case,
)
from fhir_derm_pa.cli import app
from fhir_derm_pa.terminology import EXT

from .conftest import ROOT, resource
from .test_step_therapy import single

CASES = json.loads((ROOT / "data/sample/discontinuation_cases.json").read_text())


def scenario(example):
    data = load_example_case().model_dump(mode="json")
    data["prior_trials"] = deepcopy(example["prior_trials"])
    policy = PolicyEngine.builtin().policy.model_dump(mode="json", exclude_unset=True)
    policy["rules"]["topical"].update(example["rule_options"])
    return ClinicalCaseInput.model_validate_json(json.dumps(data)), PolicyEngine(
        Policy.model_validate(policy)
    )


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize("example", CASES, ids=[c["id"] for c in CASES])
def test_pharmacy_cases_a_to_e(example, version):
    case, engine = scenario(example)
    direct = engine.evaluate(case)
    bundle = BundleBuilder(version).build(case)
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert direct.status == verdict.status == example["expected_status"]
    finding = next(r for r in verdict.results if r.rule_id == "topical")
    assert [f.code for f in finding.findings] == example["expected_codes"]
    assert next(r for r in verdict.results if r.rule_id == "diagnosis").state == "pass"
    if example["id"] == "B":
        assert finding.findings[0].duration_days == 7
        assert finding.findings[0].minimum_days == 0
    if example["id"] in {"C", "D"}:
        statement = resource(bundle, "MedicationStatement")
        assert "effectivePeriod" not in statement
        assert not any(e["url"] == EXT + "duration-days" for e in statement["extension"])
        assert statement["status"] == ("not-taken" if version == "R4" else "recorded")
        assert finding.findings[0].duration_days is None
    if example["id"] == "C":
        assert "actual treatment trial missing" in finding.reason
        assert "diagnosis" not in finding.reason.lower()
    if example["id"] == "D":
        assert "0 trials, 1 explicit bypasses" in finding.reason
    if example["id"] == "E":
        assert "RxNorm 5492: coded discontinuation reason missing" in finding.reason


def test_early_intolerance_requires_explicit_policy_exception():
    case, _ = scenario(CASES[1])
    strict = single({"kind": "trial", "therapy_class": "topical_corticosteroid", "min_days": 28})
    verdict = strict.evaluate(case)
    assert verdict.status == "not_ready"
    assert verdict.results[0].findings[0].minimum_days == 28
    assert verdict.results[0].findings[0].code == "duration_too_short"


def test_contraindication_requires_policy_permission():
    case, _ = scenario(CASES[3])
    strict = single(
        {"kind": "trial", "therapy_class": "topical_calcineurin_inhibitor", "min_days": 28}
    )
    verdict = strict.evaluate(case)
    assert verdict.status == "insufficient_data"
    assert verdict.results[0].findings[0].code == "contraindication_not_accepted"


def test_nonuse_cannot_be_allowed_by_unknown_outcome_or_zero_duration():
    case, _ = scenario(CASES[2])
    engine = single(
        {
            "kind": "trial",
            "therapy_class": "topical_corticosteroid",
            "min_days": 0,
            "intolerance_min_days": 0,
            "allow_contraindication": True,
            "outcomes": ["unknown"],
        }
    )
    assert engine.evaluate(case).status == "insufficient_data"
    data = case.model_dump(mode="json")
    data["prior_trials"] = [{"rxnorm": "2590", "therapy_class": "topical_corticosteroid"}]
    unknown = ClinicalCaseInput.model_validate_json(json.dumps(data))
    assert engine.evaluate(unknown).status == "insufficient_data"
    assert engine.evaluate(unknown).results[0].findings[0].code == "missing_discontinuation_reason"


@pytest.mark.parametrize(
    "change,code",
    [
        ({"documented_on": None}, "missing_evidence_date"),
        ({"documented_on": "2023-01-01"}, "stale_evidence"),
        ({"documented_on": "2024-02-02"}, "contraindication_bypass"),
    ],
)
def test_nonuse_recency_uses_documentation_date(change, code):
    example = deepcopy(CASES[3])
    example["prior_trials"][0].update(change)
    case, engine = scenario(example)
    verdict = engine.evaluate(case)
    f = next(r for r in verdict.results if r.rule_id == "topical").findings[0]
    assert f.code == code
    assert (verdict.status == "ready") == (code == "contraindication_bypass")


@pytest.mark.parametrize(
    "outcome,reason", [("failure", "failed"), ("intolerance", "not_tolerated")]
)
@pytest.mark.parametrize("version", ["R4", "R5"])
def test_legacy_coded_outcome_migration(outcome, reason, version):
    data = load_example_case().model_dump(mode="json")
    trial = data["prior_trials"][0]
    trial.pop("discontinuation_reason")
    trial["outcome"] = outcome
    case = ClinicalCaseInput.model_validate_json(json.dumps(data))
    assert case.prior_trials[0].discontinuation_reason == reason
    bundle = BundleBuilder(version).build(case)
    statement = resource(bundle, "MedicationStatement")
    statement["extension"] = [
        e for e in statement["extension"] if e["url"] != EXT + "discontinuation-reason"
    ]
    verdict = PolicyEngine.builtin().evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "ready"
    assert any(i.code == "legacy-trial-outcome" for i in verdict.diagnostics)


@pytest.mark.parametrize(
    "reason,outcome",
    [
        ("failed", "intolerance"),
        ("not_tolerated", "failure"),
        ("contraindicated", "failure"),
        ("never_dispensed", "success"),
        ("not-a-supported-code", "unknown"),
    ],
)
def test_reason_validation_rejects_conflicts_and_unknown_codes(reason, outcome):
    with pytest.raises(ValidationError):
        PriorMedicationTrial(
            rxnorm="2590",
            therapy_class="topical_corticosteroid",
            start=date(2025, 1, 1),
            end=date(2025, 1, 29),
            discontinuation_reason=reason,
            outcome=outcome,
        )


@pytest.mark.parametrize(
    "change",
    [
        {"discontinuation_reason": "never_dispensed", "start": "2025-01-01", "end": "2025-01-29"},
        {"discontinuation_reason": "failed"},
        {"discontinuation_reason": "not_tolerated"},
        {"discontinuation_reason": "contraindicated", "start": "2025-01-01"},
        {"discontinuation_reason": "contraindicated", "documented_on": "2026-01-01"},
    ],
)
def test_dates_do_not_invent_exposure_or_allow_future_documentation(change):
    data = load_example_case().model_dump(mode="json")
    data["prior_trials"] = [{"rxnorm": "2590", "therapy_class": "topical_corticosteroid", **change}]
    with pytest.raises(ValidationError):
        ClinicalCaseInput.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize(
    "mutation",
    [
        "unknown-reason",
        "conflicting-outcome",
        "fabricated-period",
        "fabricated-duration",
        "conflicting-status",
    ],
)
def test_imported_reason_semantics_reject_contradictions(version, mutation):
    case, engine = scenario(CASES[2])
    bundle = BundleBuilder(version).build(case)
    statement = resource(bundle, "MedicationStatement")
    if mutation == "unknown-reason":
        next(e for e in statement["extension"] if e["url"] == EXT + "discontinuation-reason")[
            "valueCode"
        ] = "not-supported"
    elif mutation == "conflicting-outcome":
        next(e for e in statement["extension"] if e["url"] == EXT + "trial-outcome")[
            "valueCode"
        ] = "failure"
    elif mutation == "fabricated-period":
        statement["effectivePeriod"] = {"start": "2025-01-01", "end": "2025-01-29"}
    elif mutation == "fabricated-duration":
        statement["extension"].append({"url": EXT + "duration-days", "valueInteger": 28})
    else:
        if version == "R5":
            statement["status"] = "not-taken"  # Not an R5 statement status.
        else:
            statement["status"] = "completed"
    assert engine.evaluate_bundle(bundle, SemanticValidator(version)).status == "invalid"


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_unknown_history_with_no_exposure_is_not_completed(version):
    example = deepcopy(CASES[2])
    example["prior_trials"][0].pop("discontinuation_reason")
    case, engine = scenario(example)
    bundle = BundleBuilder(version).build(case)
    assert resource(bundle, "MedicationStatement")["status"] == (
        "unknown" if version == "R4" else "recorded"
    )
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "insufficient_data"
    assert (
        next(r for r in verdict.results if r.rule_id == "topical").findings[0].code
        == "missing_discontinuation_reason"
    )


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_notes_are_not_echoed_into_findings_or_privacy_projection(version):
    example = deepcopy(CASES[1])
    example["prior_trials"][0]["discontinuation_note"] = "PRIVATE-NOTE-SECRET"
    case, engine = scenario(example)
    bundle = BundleBuilder(version).build(case)
    assert "PRIVATE-NOTE-SECRET" in json.dumps(bundle)
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "ready"
    assert "PRIVATE-NOTE-SECRET" not in verdict.model_dump_json()
    assert "PRIVATE-NOTE-SECRET" not in json.dumps(anonymize_bundle(bundle, version))


def test_cli_finding_and_private_validation_errors(tmp_path):
    case, _ = scenario(CASES[2])
    bundle = BundleBuilder().build(case)
    path = tmp_path / "bundle.json"
    path.write_text(json.dumps(bundle))
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "evaluate-policy",
            str(path),
            "-p",
            str(ROOT / "policies/psoriasis_il17_il23_step_therapy.yaml"),
        ],
    )
    assert result.exit_code == 1
    assert "never_dispensed" in result.stdout
    data = case.model_dump(mode="json")
    data["prior_trials"][0].update(outcome="failure", discontinuation_note="PRIVATE-SECRET")
    path.write_text(json.dumps(data))
    result = runner.invoke(app, ["build-bundle", str(path)])
    assert result.exit_code == 2
    assert "PRIVATE-SECRET" not in result.output


def test_distinct_medications_include_bypasses_without_double_counting():
    example = deepcopy(CASES[3])
    example["rule_options"]["min_count"] = 2
    example["prior_trials"] *= 2
    case, engine = scenario(example)
    assert engine.evaluate(case).status == "insufficient_data"


def test_legacy_success_remains_explicitly_configurable():
    data = load_example_case().model_dump(mode="json")
    data["prior_trials"][0].update(outcome="success", discontinuation_reason=None)
    case = ClinicalCaseInput.model_validate_json(json.dumps(data))
    engine = single(
        {
            "kind": "trial",
            "therapy_class": "topical_corticosteroid",
            "outcomes": ["success"],
            "min_days": 28,
        }
    )
    assert engine.evaluate(case).status == "ready"


def test_long_intolerance_trial_does_not_claim_a_duration_exception():
    example = deepcopy(CASES[1])
    example["prior_trials"][0]["start"] = "2024-11-30"
    case, engine = scenario(example)
    verdict = engine.evaluate(case)
    assert verdict.status == "ready"
    assert (
        next(r for r in verdict.results if r.rule_id == "topical").findings[0].code
        == "qualified_trial"
    )


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_imported_free_text_does_not_participate_in_readiness(version):
    case, engine = scenario(CASES[1])
    bundle = BundleBuilder(version).build(case)
    resource(bundle, "MedicationStatement")["note"] = [{"text": "PRIVATE-LONG-NOTE " * 300}]
    verdict = engine.evaluate_bundle(bundle, SemanticValidator(version))
    assert verdict.status == "ready"
    assert "PRIVATE-LONG-NOTE" not in verdict.model_dump_json()
