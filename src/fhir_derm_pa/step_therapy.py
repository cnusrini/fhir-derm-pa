# SPDX-License-Identifier: Apache-2.0
"""Bounded declarative policy graphs with explicit missing-evidence outcomes."""

import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field, ValidationError, model_validator

from .exceptions import PolicyError
from .models import (
    AuditVerdict,
    ClinicalCaseInput,
    Metric,
    Outcome,
    RuleResult,
    State,
    StrictModel,
    ValidationIssue,
)
from .validator import SemanticValidator, concept, extensions


def _default_outcomes() -> list[Outcome]:
    return ["failure", "intolerance"]


class Rule(StrictModel):
    """A named all/any node or one typed clinical predicate."""

    kind: Literal["all", "any", "severity", "diagnosis", "trial"]
    children: list[str] = Field(default_factory=list, max_length=128)
    metric: Metric | None = None
    minimum: float | None = Field(default=None, ge=0)
    max_age_days: int | None = Field(default=None, ge=0)
    system: str | None = None
    codes: list[str] = Field(default_factory=list, max_length=128)
    therapy_class: str | None = None
    min_days: int = Field(default=0, ge=0)
    min_count: int = Field(default=1, ge=1)
    outcomes: list[Outcome] = Field(default_factory=_default_outcomes)

    @model_validator(mode="after")
    def shape(self) -> "Rule":
        required = {
            "all": {"children"},
            "any": {"children"},
            "severity": {"metric", "minimum"},
            "diagnosis": {"system", "codes"},
            "trial": {"therapy_class"},
        }[self.kind]
        allowed = (
            required
            | {"kind"}
            | {
                "severity": {"max_age_days"},
                "trial": {"min_days", "min_count", "outcomes"},
            }.get(self.kind, set())
        )
        if self.model_fields_set - allowed:
            raise ValueError("Fields are incompatible with rule kind")
        if any(getattr(self, key) is None or getattr(self, key) == [] for key in required):
            raise ValueError("Missing required rule predicate")
        if self.kind == "trial" and not self.outcomes:
            raise ValueError("Trial rule needs at least one qualifying outcome")
        return self


class Policy(StrictModel):
    """Versioned illustrative graph. Nodes are referenced by dictionary key."""

    id: str = Field(pattern=r"^[a-z0-9_-]{1,80}$")
    version: str = Field(min_length=1, max_length=32)
    description: str = Field(max_length=2000)
    illustrative: Literal[True] = True
    requested_rxnorm: list[str] = Field(default_factory=list, max_length=128)
    root: str
    rules: dict[str, Rule] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def graph(self) -> "Policy":
        visited: set[str] = set()
        active: set[str] = set()

        def walk(node: str) -> None:
            if node not in self.rules:
                raise ValueError("Unknown graph node")
            if node in active:
                raise ValueError("Cycle in policy graph")
            if node in visited:
                return
            active.add(node)
            for child in self.rules[node].children:
                walk(child)
            active.remove(node)
            visited.add(node)

        walk(self.root)
        if visited != set(self.rules):
            raise ValueError("Unreachable policy nodes")
        return self


class PolicyEngine:
    """Load safe YAML and evaluate all nodes once without Python expressions."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy

    @classmethod
    def from_yaml(cls, path: str | Path) -> "PolicyEngine":
        """Read a local UTF-8 YAML policy (at most 128 KiB)."""
        try:
            with Path(path).open(encoding="utf-8") as handle:
                text = handle.read(131073)
            if len(text) > 131072:
                raise PolicyError("Policy exceeds 128 KiB")
            # Reject aliases and duplicate keys: both can hide graph changes.
            for token in yaml.scan(text):
                if isinstance(token, (yaml.tokens.AliasToken, yaml.tokens.AnchorToken)):
                    raise PolicyError("YAML anchors and aliases are not supported")
            document = yaml.compose(text, Loader=yaml.SafeLoader)

            def check_keys(node: yaml.Node | None) -> None:
                if isinstance(node, yaml.MappingNode):
                    if any(not isinstance(key, yaml.ScalarNode) for key, _ in node.value):
                        raise PolicyError("YAML mapping keys must be scalars")
                    keys = [key.value for key, _ in node.value]
                    if len(set(keys)) != len(keys):
                        raise PolicyError("Duplicate YAML mapping keys")
                    for _, child in node.value:
                        check_keys(child)
                elif isinstance(node, yaml.SequenceNode):
                    for child in node.value:
                        check_keys(child)

            check_keys(document)
            return cls(Policy.model_validate(yaml.safe_load(text)))
        except (OSError, yaml.YAMLError, ValidationError, RecursionError) as exc:
            raise PolicyError("Invalid policy file or graph") from exc

    def evaluate(self, case: ClinicalCaseInput) -> AuditVerdict:
        """Evaluate normalized facts; missing evidence never counts as a pass."""
        if (
            self.policy.requested_rxnorm
            and case.requested_therapy.rxnorm not in self.policy.requested_rxnorm
        ):
            return AuditVerdict(
                policy_id=self.policy.id,
                policy_version=self.policy.version,
                status="not_ready",
                results=[
                    RuleResult(
                        rule_id="requested-therapy",
                        state="fail",
                        reason="Requested therapy is outside policy scope",
                    )
                ],
            )
        results: dict[str, RuleResult] = {}

        def evaluate(node: str) -> State:
            if node in results:
                return results[node].state
            rule = self.policy.rules[node]
            state: State
            if rule.kind in {"all", "any"}:
                children = [evaluate(c) for c in rule.children]
                if rule.kind == "all":
                    state = (
                        "fail"
                        if "fail" in children
                        else "unknown"
                        if "unknown" in children
                        else "pass"
                    )
                else:
                    state = (
                        "pass"
                        if "pass" in children
                        else "unknown"
                        if "unknown" in children
                        else "fail"
                    )
                reason = f"{rule.kind} child outcomes combined"
            elif rule.kind == "diagnosis":
                if not case.diagnoses:
                    state = "unknown"
                else:
                    state = (
                        "pass"
                        if any(
                            d.system == rule.system and d.code in rule.codes for d in case.diagnoses
                        )
                        else "fail"
                    )
                reason = "Diagnosis evidence checked"
            elif rule.kind == "severity":
                observations = [o for o in case.observations if o.metric == rule.metric]
                if not observations:
                    state = "unknown"
                else:
                    latest_date = max(o.measured_on for o in observations)
                    latest = [o for o in observations if o.measured_on == latest_date]
                    if len({o.value for o in latest}) > 1 or (
                        rule.max_age_days is not None
                        and (case.as_of - latest_date).days > rule.max_age_days
                    ):
                        state = "unknown"
                    else:
                        assert rule.minimum is not None
                        state = "pass" if latest[0].value >= rule.minimum else "fail"
                reason = "Latest non-conflicting severity evidence checked"
            else:
                trials = [t for t in case.prior_trials if t.therapy_class == rule.therapy_class]
                qualified = {
                    t.rxnorm
                    for t in trials
                    if t.duration_days >= rule.min_days and t.outcome in rule.outcomes
                }
                if len(qualified) >= rule.min_count:
                    state = "pass"
                elif not trials or any(t.outcome == "unknown" for t in trials):
                    state = "unknown"
                else:
                    state = "fail"
                reason = "Distinct medications with qualifying duration and outcome checked"
            results[node] = RuleResult(rule_id=node, state=state, reason=reason)
            return state

        state = evaluate(self.policy.root)
        statuses: dict[State, Literal["ready", "not_ready", "insufficient_data"]] = {
            "pass": "ready",
            "fail": "not_ready",
            "unknown": "insufficient_data",
        }
        status = statuses[state]
        return AuditVerdict(
            policy_id=self.policy.id,
            policy_version=self.policy.version,
            status=status,
            results=list(results.values()),
        )

    def evaluate_bundle(
        self,
        bundle: dict[str, Any],
        validator: SemanticValidator | None = None,
    ) -> AuditVerdict:
        """Validate and normalize a one-patient bundle before evaluating policy."""
        validator = validator or SemanticValidator()
        report = validator.validate(bundle)
        if report.valid:
            try:
                case = _case_from_bundle(bundle, validator)
                verdict = self.evaluate(case)
                verdict.diagnostics = report.issues
                return verdict
            except (ValidationError, KeyError, ValueError, IndexError, TypeError):
                report.issues.append(
                    ValidationIssue(
                        severity="error",
                        code="evidence",
                        path="entry",
                        message="Bundle lacks complete dated evidence needed for normalization",
                    )
                )
        return AuditVerdict(
            policy_id=self.policy.id,
            policy_version=self.policy.version,
            status="invalid",
            diagnostics=report.issues,
        )


def _case_from_bundle(bundle: dict[str, Any], validator: SemanticValidator) -> ClinicalCaseInput:
    rs = [entry["resource"] for entry in bundle["entry"]]
    patient = next(r for r in rs if r["resourceType"] == "Patient")
    request = next(r for r in rs if r["resourceType"] == "MedicationRequest")
    repeat = request["dosageInstruction"][0]["timing"]["repeat"]
    dose = request["dosageInstruction"][0]["doseAndRate"][0]["doseQuantity"]
    if repeat["periodUnit"] != "d":
        raise ValueError("Only day-based dosage periods supported")
    from .terminology import DIAGNOSES, RXNORM

    def rxnorm(r: dict[str, Any]) -> str:
        return str(next(c["code"] for c in concept(r)["coding"] if c["system"] == RXNORM))

    data: dict[str, Any] = {
        "patient_id": patient.get("id", "patient"),
        "as_of": request["authoredOn"][:10],
        "gender": patient.get("gender", "unknown"),
        "requested_therapy": {
            "rxnorm": rxnorm(request),
            "dose": dose["value"],
            "unit": dose["code"],
            "frequency": repeat["frequency"],
            "period_days": repeat["period"],
        },
        "diagnoses": [
            {"system": c["system"], "code": c["code"]}
            for r in rs
            if r["resourceType"] == "Condition"
            and any(c["code"] == "active" for c in r.get("clinicalStatus", {}).get("coding", []))
            for c in r["code"]["coding"]
            if c.get("code") in DIAGNOSES.get(c.get("system", ""), set())
        ],
        "observations": [
            {
                "metric": validator.metric(r),
                "value": r["valueQuantity"]["value"],
                "measured_on": r["effectiveDateTime"][:10],
            }
            for r in rs
            if r["resourceType"] == "Observation"
            and r["status"] in {"final", "amended", "corrected"}
        ],
        "prior_trials": [
            {
                "rxnorm": rxnorm(r),
                "therapy_class": extensions(r)["therapy-class"],
                "start": r["effectivePeriod"]["start"],
                "end": r["effectivePeriod"]["end"],
                "outcome": extensions(r).get("trial-outcome", "unknown"),
            }
            for r in rs
            if r["resourceType"] == "MedicationStatement"
            and r["status"] in {"completed", "recorded"}
        ],
    }
    return ClinicalCaseInput.model_validate_json(json.dumps(data))
