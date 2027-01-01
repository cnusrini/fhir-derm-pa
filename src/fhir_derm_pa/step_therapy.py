# SPDX-License-Identifier: Apache-2.0
"""Bounded declarative policy graphs with explicit missing-evidence outcomes."""

import json
from collections.abc import Set
from datetime import date
from importlib.resources import as_file
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field, ValidationError, model_validator

from .examples import _example_resource
from .exceptions import PolicyError
from .models import (
    AuditVerdict,
    ClinicalCaseInput,
    Metric,
    Outcome,
    PriorMedicationTrial,
    RuleResult,
    State,
    StrictModel,
    TrialFinding,
    TrialFindingCode,
    ValidationIssue,
)
from .terminology import diagnosis_code_valid
from .validator import SemanticValidator, concept, eligible_condition, extensions, trial_candidate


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
    intolerance_min_days: int | None = Field(default=None, ge=0)
    allow_contraindication: bool = False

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
                "trial": {
                    "min_days",
                    "min_count",
                    "outcomes",
                    "max_age_days",
                    "intolerance_min_days",
                    "allow_contraindication",
                },
            }.get(self.kind, set())
        )
        if self.model_fields_set - allowed:
            raise ValueError("Fields are incompatible with rule kind")
        if any(getattr(self, key) is None or getattr(self, key) == [] for key in required):
            raise ValueError("Missing required rule predicate")
        if self.kind == "trial" and not self.outcomes:
            raise ValueError("Trial rule needs at least one qualifying outcome")
        if self.kind == "diagnosis" and any(
            not diagnosis_code_valid(self.system or "", code) for code in self.codes
        ):
            raise ValueError("Invalid diagnosis system or code syntax")
        return self


def _trial_finding(trial: PriorMedicationTrial, rule: Rule, as_of: date) -> TrialFinding:
    reason = trial.discontinuation_reason
    minimum = (
        rule.intolerance_min_days
        if reason == "not_tolerated" and rule.intolerance_min_days is not None
        else rule.min_days
    )
    code: TrialFindingCode
    state: State
    if reason == "never_dispensed":
        state, code = "fail", "never_dispensed"
    elif reason is None and trial.outcome == "unknown":
        state, code = "unknown", "missing_discontinuation_reason"
    elif rule.max_age_days is not None and trial.evidence_date is None:
        state, code = "unknown", "missing_evidence_date"
    elif (
        rule.max_age_days is not None
        and trial.evidence_date is not None
        and (as_of - trial.evidence_date).days > rule.max_age_days
    ):
        state, code = "unknown", "stale_evidence"
    elif reason == "contraindicated":
        state, code = (
            ("pass", "contraindication_bypass")
            if rule.allow_contraindication
            else ("fail", "contraindication_not_accepted")
        )
    elif trial.outcome not in rule.outcomes:
        state, code = "fail", "outcome_not_qualifying"
    elif trial.duration_days is None or trial.duration_days < minimum:
        state, code = "fail", "duration_too_short"
    else:
        state = "pass"
        code = (
            "intolerance_exception"
            if reason == "not_tolerated"
            and minimum < rule.min_days
            and trial.duration_days is not None
            and trial.duration_days < rule.min_days
            else "qualified_trial"
        )
    return TrialFinding(
        rxnorm=trial.rxnorm,
        discontinuation_reason=reason,
        duration_days=trial.duration_days,
        minimum_days=minimum
        if reason in {"failed", "not_tolerated"} or trial.outcome == "success"
        else None,
        state=state,
        code=code,
    )


def _evaluate_trial(rule: Rule, case: ClinicalCaseInput, node: str) -> RuleResult:
    findings = [
        _trial_finding(t, rule, case.as_of)
        for t in case.prior_trials
        if t.therapy_class == rule.therapy_class
    ]
    qualified = {f.rxnorm for f in findings if f.state == "pass"}
    available = {
        f.rxnorm
        for f in findings
        if f.code not in {"stale_evidence", "missing_evidence_date"}
        and (f.duration_days is not None or f.code == "contraindication_bypass")
    }
    state: State = (
        "pass"
        if len(qualified) >= rule.min_count
        else "unknown"
        if len(available) < rule.min_count or any(f.state == "unknown" for f in findings)
        else "fail"
    )
    labels: dict[TrialFindingCode, str] = {
        "qualified_trial": "qualifying completed trial",
        "intolerance_exception": "early intolerance accepted by explicit duration exception",
        "contraindication_bypass": "coded contraindication bypass explicitly accepted by policy",
        "contraindication_not_accepted": (
            "contraindication bypass is not enabled; qualifying trial missing"
        ),
        "never_dispensed": "never dispensed or started; actual treatment trial missing",
        "missing_discontinuation_reason": "coded discontinuation reason missing",
        "duration_too_short": "documented exposure is shorter than the policy minimum",
        "outcome_not_qualifying": "documented outcome does not qualify",
        "stale_evidence": "evidence exceeds the policy age limit",
        "missing_evidence_date": "dated evidence required for the policy age limit",
    }
    trials = {
        f.rxnorm for f in findings if f.state == "pass" and f.code != "contraindication_bypass"
    }
    bypasses = qualified - trials
    detail = "; ".join(f"RxNorm {f.rxnorm}: {labels[f.code]}" for f in findings)
    return RuleResult(
        rule_id=node,
        state=state,
        reason=(
            f"{len(qualified)} of {rule.min_count} distinct medication prerequisites met "
            f"({len(trials)} trials, {len(bypasses)} explicit bypasses). "
            + (detail or "Documented treatment trial missing")
        ),
        findings=findings,
    )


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
    def builtin(cls, name: str = "psoriasis") -> "PolicyEngine":
        """Load a shipped illustrative policy by example name, without a clone."""
        with as_file(_example_resource(name, policy=True)) as path:
            return cls.from_yaml(path)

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
                diagnoses = [d for d in case.diagnoses if d.verification_status == "confirmed"]
                if not diagnoses:
                    state = "unknown"
                else:
                    state = (
                        "pass"
                        if any(d.system == rule.system and d.code in rule.codes for d in diagnoses)
                        else "fail"
                    )
                reason = "Confirmed diagnosis evidence checked"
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
                results[node] = _evaluate_trial(rule, case, node)
                return results[node].state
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
                diagnosis_codes = {
                    (r.system, c)
                    for r in self.policy.rules.values()
                    if r.kind == "diagnosis"
                    for c in r.codes
                }
                metrics = {r.metric for r in self.policy.rules.values() if r.kind == "severity"}
                trial_classes = {
                    r.therapy_class for r in self.policy.rules.values() if r.kind == "trial"
                }
                for i, entry in enumerate(bundle["entry"]):
                    r = entry["resource"]
                    unused = (
                        (
                            r["resourceType"] == "Condition"
                            and eligible_condition(r)
                            and not any(
                                (c.get("system"), c.get("code")) in diagnosis_codes
                                for c in r.get("code", {}).get("coding", [])
                            )
                        )
                        or (
                            r["resourceType"] == "Observation"
                            and validator.metric(r) is not None
                            and validator.metric(r) not in metrics
                        )
                        or (
                            r["resourceType"] == "MedicationStatement"
                            and trial_candidate(r)
                            and extensions(r).get("therapy-class") not in trial_classes
                        )
                    )
                    if unused:
                        report.issues.append(
                            ValidationIssue(
                                severity="warning",
                                code="evidence-ignored",
                                path=f"entry.{i}.resource",
                                message="Record is outside this policy's configured predicates",
                            )
                        )
                case = _case_from_bundle(bundle, validator, diagnosis_codes, metrics, trial_classes)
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


def _case_from_bundle(
    bundle: dict[str, Any],
    validator: SemanticValidator,
    diagnosis_codes: set[tuple[str | None, str]],
    metrics: Set[str | None],
    trial_classes: Set[str | None],
) -> ClinicalCaseInput:
    rs = [entry["resource"] for entry in bundle["entry"]]
    patient = next(r for r in rs if r["resourceType"] == "Patient")
    request = next(r for r in rs if r["resourceType"] == "MedicationRequest")
    repeat = request["dosageInstruction"][0]["timing"]["repeat"]
    dose = request["dosageInstruction"][0]["doseAndRate"][0]["doseQuantity"]
    if repeat["periodUnit"] != "d":
        raise ValueError("Only day-based dosage periods supported")
    from .terminology import RXNORM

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
            if r["resourceType"] == "Condition" and eligible_condition(r)
            for c in r["code"]["coding"]
            if (c.get("system"), c.get("code")) in diagnosis_codes
        ],
        "observations": [
            {
                "metric": validator.metric(r),
                "value": r["valueQuantity"]["value"],
                "measured_on": r["effectiveDateTime"][:10],
            }
            for r in rs
            if r["resourceType"] == "Observation"
            and validator.metric(r) is not None
            and validator.metric(r) in metrics
            and r["status"] in {"final", "amended", "corrected"}
        ],
        "prior_trials": [
            {
                "rxnorm": rxnorm(r),
                "therapy_class": extensions(r)["therapy-class"],
                "start": r.get("effectivePeriod", {}).get("start"),
                "end": r.get("effectivePeriod", {}).get("end"),
                "outcome": extensions(r).get("trial-outcome", "unknown"),
                "discontinuation_reason": extensions(r).get("discontinuation-reason"),
                "documented_on": r["dateAsserted"][:10] if "dateAsserted" in r else None,
            }
            for r in rs
            if r["resourceType"] == "MedicationStatement"
            and trial_candidate(r)
            and extensions(r).get("therapy-class") in trial_classes
        ],
    }
    return ClinicalCaseInput.model_validate_json(json.dumps(data))
