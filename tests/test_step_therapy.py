# SPDX-License-Identifier: Apache-2.0
"""Graph security, three-valued logic and evidence normalization."""

import json
from datetime import date

import pytest
from pydantic import ValidationError

from fhir_derm_pa import BundleBuilder, ClinicalCaseInput, Policy, PolicyEngine, PolicyError, Rule
from fhir_derm_pa.validator import SemanticValidator

from .conftest import ROOT, resource


def single(rule, **kwargs):
    return PolicyEngine(
        Policy(
            id="test",
            version="1",
            description="Test only",
            root="root",
            rules={"root": Rule(**rule)},
            **kwargs,
        )
    )


def changed(case_data, **kwargs):
    return ClinicalCaseInput.model_validate_json(json.dumps({**case_data, **kwargs}))


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_ready_round_trip(case, engine, version):
    assert engine.evaluate(case).status == "ready"
    verdict = engine.evaluate_bundle(BundleBuilder(version).build(case), SemanticValidator(version))
    assert verdict.status == "ready"
    assert verdict.results[-1].rule_id == "eligible"


def test_atopic_sample():
    engine = PolicyEngine.from_yaml(ROOT / "policies/atopic_dermatitis_biologic_step_therapy.yaml")
    bundle = json.loads((ROOT / "data/sample/synthetic_atopic_derm_bundle.json").read_text())
    assert engine.evaluate_bundle(bundle).status == "ready"


def test_scope(case):
    engine = single(
        {"kind": "severity", "metric": "BSA", "minimum": 10.0}, requested_rxnorm=["123"]
    )
    assert engine.evaluate(case).status == "not_ready"


@pytest.mark.parametrize(
    "diagnoses,status",
    [
        ([], "insufficient_data"),
        ([{"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": "L20.9"}], "not_ready"),
    ],
)
def test_diagnosis_evidence(case_data, diagnoses, status):
    engine = single(
        {"kind": "diagnosis", "system": "http://hl7.org/fhir/sid/icd-10-cm", "codes": ["L40.0"]}
    )
    assert engine.evaluate(changed(case_data, diagnoses=diagnoses)).status == status


@pytest.mark.parametrize(
    "observations,status",
    [
        ([], "insufficient_data"),
        ([{"metric": "BSA", "value": 9.0, "measured_on": "2025-01-30"}], "not_ready"),
        ([{"metric": "BSA", "value": 18.0, "measured_on": "2024-01-30"}], "insufficient_data"),
        (
            [
                {"metric": "BSA", "value": 18.0, "measured_on": "2025-01-30"},
                {"metric": "BSA", "value": 9.0, "measured_on": "2025-01-30"},
            ],
            "insufficient_data",
        ),
        (
            [
                {"metric": "BSA", "value": 18.0, "measured_on": "2025-01-01"},
                {"metric": "BSA", "value": 9.0, "measured_on": "2025-01-30"},
            ],
            "not_ready",
        ),
    ],
)
def test_severity_evidence(case_data, observations, status):
    engine = single({"kind": "severity", "metric": "BSA", "minimum": 10.0, "max_age_days": 180})
    assert engine.evaluate(changed(case_data, observations=observations)).status == status


@pytest.mark.parametrize(
    "outcome,days,status",
    [
        ("success", 45, "not_ready"),
        ("failure", 10, "not_ready"),
        ("unknown", 45, "insufficient_data"),
        ("intolerance", 45, "ready"),
    ],
)
def test_trial_evidence(case_data, outcome, days, status):
    trial = case_data["prior_trials"][0]
    trial.pop("discontinuation_reason", None)
    trial["outcome"] = outcome
    trial["start"] = "2024-11-05" if days == 10 else trial["start"]
    engine = single({"kind": "trial", "therapy_class": "topical_corticosteroid", "min_days": 28})
    assert engine.evaluate(changed(case_data)).status == status


def test_missing_trials(case_data):
    engine = single({"kind": "trial", "therapy_class": "topical_corticosteroid"})
    assert engine.evaluate(changed(case_data, prior_trials=[])).status == "insufficient_data"


def test_no_duplicate_medication_count(case_data):
    trials = case_data["prior_trials"] * 2
    engine = single({"kind": "trial", "therapy_class": "topical_corticosteroid", "min_count": 2})
    assert engine.evaluate(changed(case_data, prior_trials=trials)).status == "insufficient_data"


@pytest.mark.parametrize(
    "kind,children,expected",
    [
        ("all", ["pass", "pass"], "ready"),
        ("all", ["pass", "unknown"], "insufficient_data"),
        ("all", ["fail", "unknown"], "not_ready"),
        ("any", ["fail", "fail"], "not_ready"),
        ("any", ["pass", "unknown"], "ready"),
        ("any", ["fail", "unknown"], "insufficient_data"),
    ],
)
def test_combinators(case, kind, children, expected):
    variants = {
        "pass": Rule(kind="severity", metric="BSA", minimum=0.0),
        "fail": Rule(kind="severity", metric="BSA", minimum=100.0),
        "unknown": Rule(kind="severity", metric="IGA", minimum=0.0),
    }
    rules = {
        "root": Rule(kind=kind, children=["a", "b"]),
        "a": variants[children[0]],
        "b": variants[children[1]],
    }
    engine = PolicyEngine(
        Policy(id="test", version="1", description="test", root="root", rules=rules)
    )
    assert engine.evaluate(case).status == expected


def test_shared_node_evaluated_once(case):
    rules = {
        "root": Rule(kind="all", children=["a", "a"]),
        "a": Rule(kind="severity", metric="BSA", minimum=0.0),
    }
    verdict = PolicyEngine(
        Policy(id="test", version="1", description="test", root="root", rules=rules)
    ).evaluate(case)
    assert len(verdict.results) == 2


@pytest.mark.parametrize(
    "rule",
    [
        {"kind": "all"},
        {"kind": "severity", "metric": "BSA"},
        {"kind": "diagnosis", "system": "a"},
        {"kind": "trial"},
        {"kind": "trial", "therapy_class": "test", "outcomes": []},
        {"kind": "trial", "therapy_class": "test", "metric": "BSA"},
        {"kind": "eval", "expression": "1+1"},
    ],
)
def test_invalid_rule(rule):
    with pytest.raises(ValidationError):
        Rule(**rule)


@pytest.mark.parametrize(
    "root,rules",
    [
        ("missing", {"a": Rule(kind="all", children=["a"])}),
        ("a", {"a": Rule(kind="all", children=["a"])}),
        ("a", {"a": Rule(kind="all", children=["b"])}),
        (
            "a",
            {
                "a": Rule(kind="trial", therapy_class="test"),
                "b": Rule(kind="trial", therapy_class="test"),
            },
        ),
    ],
)
def test_invalid_graph(root, rules):
    with pytest.raises(ValidationError):
        Policy(id="test", version="1", description="test", root=root, rules=rules)


@pytest.mark.parametrize(
    "content",
    [
        "not: [valid",
        "id: x\nid: y",
        "rules: &x [*x]",
        "!!python/object:os.system {}",
        "null",
        "id: x\nrules: [\n  - a: 1\n    a: 2\n]",
        "#" * 131073,
    ],
)
def test_bad_yaml(tmp_path, content):
    path = tmp_path / "bad.yaml"
    path.write_text(content)
    with pytest.raises(PolicyError):
        PolicyEngine.from_yaml(path)


def test_unreadable_yaml(tmp_path):
    with pytest.raises(PolicyError):
        PolicyEngine.from_yaml(tmp_path / "missing.yaml")


def test_invalid_bundle(engine, bundle):
    bundle["entry"] = []
    assert engine.evaluate_bundle(bundle).status == "invalid"


@pytest.mark.parametrize(
    "change", ["missing-date", "unsupported-period", "future-date", "missing-class"]
)
def test_unusable_evidence(engine, bundle, change):
    request = resource(bundle, "MedicationRequest")
    if change == "missing-date":
        del request["authoredOn"]
    elif change == "unsupported-period":
        request["dosageInstruction"][0]["timing"]["repeat"]["periodUnit"] = "wk"
    elif change == "future-date":
        resource(bundle, "Observation")["effectiveDateTime"] = "2026-01-01"
    else:
        trial = resource(bundle, "MedicationStatement")
        trial["extension"] = [
            e for e in trial["extension"] if not e["url"].endswith("therapy-class")
        ]
    assert engine.evaluate_bundle(bundle).status == "invalid"


def test_nonfinal_observation(engine, bundle):
    for entry in bundle["entry"]:
        if entry["resource"]["resourceType"] == "Observation":
            entry["resource"]["status"] = "preliminary"
    assert engine.evaluate_bundle(bundle).status == "insufficient_data"


def test_inactive_diagnosis(engine, bundle):
    resource(bundle, "Condition")["clinicalStatus"]["coding"][0]["code"] = "resolved"
    assert engine.evaluate_bundle(bundle).status == "insufficient_data"


def test_stale_asof(case_data, engine):
    assert engine.evaluate(changed(case_data, as_of="2026-01-01")).status == "insufficient_data"


def test_case_date_type(case):
    assert case.as_of == date(2025, 2, 1)


def test_complex_yaml_keys(tmp_path):
    path = tmp_path / "complex.yaml"
    path.write_text("? [a, b]\n: value\n")
    with pytest.raises(PolicyError):
        PolicyEngine.from_yaml(path)
