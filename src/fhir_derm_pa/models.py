# SPDX-License-Identifier: Apache-2.0
"""Strict, typed public clinical inputs and machine-readable reports."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .terminology import LIMITS, diagnosis_code_valid

FHIRVersion = Literal["R4", "R5"]
Metric = Literal["PASI", "EASI", "IGA", "BSA"]
Outcome = Literal["failure", "intolerance", "success", "unknown"]
DiscontinuationReason = Literal["failed", "not_tolerated", "contraindicated", "never_dispensed"]
REASON_OUTCOMES: dict[DiscontinuationReason, Outcome] = {
    "failed": "failure",
    "not_tolerated": "intolerance",
    "contraindicated": "unknown",
    "never_dispensed": "unknown",
}
State = Literal["pass", "fail", "unknown"]
RxCode = Annotated[str, Field(pattern=r"^[1-9][0-9]{0,9}$")]


class StrictModel(BaseModel):
    """Reject unknown fields and coercions; JSON inputs may use ISO date strings."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class DiagnosisEntry(StrictModel):
    """A diagnosis code with its canonical coding system."""

    system: Literal["http://snomed.info/sct", "http://hl7.org/fhir/sid/icd-10-cm"]
    code: str = Field(min_length=1, max_length=32)
    verification_status: Literal[
        "unconfirmed", "provisional", "differential", "confirmed", "refuted", "entered-in-error"
    ] = "confirmed"

    @model_validator(mode="after")
    def valid_code(self) -> "DiagnosisEntry":
        if not diagnosis_code_valid(self.system, self.code):
            raise ValueError("Invalid diagnosis system or code syntax")
        return self


class SeverityObservation(StrictModel):
    """One dated measurement of a named severity scale."""

    metric: Metric
    value: float = Field(ge=0)
    measured_on: date

    @model_validator(mode="after")
    def valid_score(self) -> "SeverityObservation":
        if self.value > LIMITS[self.metric]:
            raise ValueError(f"{self.metric} exceeds {LIMITS[self.metric]}")
        if self.metric == "IGA" and not self.value.is_integer():
            raise ValueError("IGA must be an integer on the 0–4 scale")
        return self


class PriorMedicationTrial(StrictModel):
    """Coded step-therapy history, including non-use; class is a caller assertion."""

    rxnorm: RxCode
    therapy_class: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    start: date | None = None
    end: date | None = None
    outcome: Outcome = "unknown"
    discontinuation_reason: DiscontinuationReason | None = None
    discontinuation_note: str | None = Field(default=None, min_length=1, max_length=2000)
    documented_on: date | None = None

    @model_validator(mode="after")
    def ordered_dates(self) -> "PriorMedicationTrial":
        # v0.1.0 coded outcomes have exact equivalents; prose is never interpreted.
        if self.discontinuation_reason is None:
            if self.outcome == "failure":
                self.discontinuation_reason = "failed"
            elif self.outcome == "intolerance":
                self.discontinuation_reason = "not_tolerated"
        if self.discontinuation_reason is not None:
            expected = REASON_OUTCOMES[self.discontinuation_reason]
            if self.outcome not in {"unknown", expected}:
                raise ValueError("Discontinuation reason conflicts with legacy outcome")
            self.outcome = expected
        if (self.start is None) != (self.end is None):
            raise ValueError("Exposure start and end must be provided together")
        if self.start is not None and self.end is not None and self.end < self.start:
            raise ValueError("Trial end precedes start")
        if self.discontinuation_reason == "never_dispensed" and self.start is not None:
            raise ValueError("Never-dispensed medication cannot have exposure dates")
        if (
            self.discontinuation_reason in {"failed", "not_tolerated"} or self.outcome == "success"
        ) and self.start is None:
            raise ValueError("Actual treatment outcomes require exposure start/end dates")
        return self

    @property
    def duration_days(self) -> int | None:
        """Elapsed exposure days, or None when no exposure is documented."""
        if self.start is None or self.end is None:
            return None
        return (self.end - self.start).days

    @property
    def evidence_date(self) -> date | None:
        """Date used by recency rules, without inventing non-use exposure dates."""
        if self.discontinuation_reason in {"contraindicated", "never_dispensed"}:
            return self.documented_on
        return self.end or self.documented_on


class RequestedTherapy(StrictModel):
    """Requested RxNorm concept and a structured quantity and interval."""

    rxnorm: RxCode
    dose: float = Field(gt=0)
    unit: Literal["mg", "g", "mL", "[IU]"] = "mg"
    frequency: int = Field(ge=1, le=24, default=1)
    period_days: float = Field(gt=0, default=1.0)


class ClinicalCaseInput(StrictModel):
    """Normalized facts for exactly one patient, with an explicit evaluation date."""

    patient_id: str = Field(pattern=r"^[A-Za-z0-9.-]{1,64}$")
    as_of: date
    birth_date: date | None = None
    gender: Literal["male", "female", "other", "unknown"] = "unknown"
    diagnoses: list[DiagnosisEntry] = Field(default_factory=list, max_length=32)
    observations: list[SeverityObservation] = Field(default_factory=list, max_length=256)
    prior_trials: list[PriorMedicationTrial] = Field(default_factory=list, max_length=256)
    requested_therapy: RequestedTherapy

    @model_validator(mode="after")
    def plausible_dates(self) -> "ClinicalCaseInput":
        if self.birth_date and self.birth_date > self.as_of:
            raise ValueError("Birth date is after evaluation date")
        if any(o.measured_on > self.as_of for o in self.observations):
            raise ValueError("Observation is after evaluation date")
        if any(t.end is not None and t.end > self.as_of for t in self.prior_trials):
            raise ValueError("Trial is after evaluation date")
        if any(
            t.documented_on is not None and t.documented_on > self.as_of for t in self.prior_trials
        ):
            raise ValueError("Trial documentation is after evaluation date")
        return self


class ValidationIssue(StrictModel):
    """One path-addressed diagnostic; raw clinical values are not included."""

    severity: Literal["error", "warning"]
    code: str
    path: str
    message: str


class ValidationReport(StrictModel):
    """Structural and semantic diagnostics for the selected FHIR release."""

    fhir_version: FHIRVersion
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def valid(self) -> bool:
        """True when no error diagnostics exist; warnings still require review."""
        return not any(i.severity == "error" for i in self.issues)

    def as_dict(self) -> dict[str, object]:
        """Serialize with the computed validity flag."""
        return {**self.model_dump(mode="json"), "valid": self.valid}


TrialFindingCode = Literal[
    "qualified_trial",
    "intolerance_exception",
    "contraindication_bypass",
    "contraindication_not_accepted",
    "never_dispensed",
    "missing_discontinuation_reason",
    "duration_too_short",
    "outcome_not_qualifying",
    "stale_evidence",
    "missing_evidence_date",
]


class TrialFinding(StrictModel):
    """One coded medication finding; free-text clinical notes are never echoed."""

    rxnorm: RxCode
    discontinuation_reason: DiscontinuationReason | None = None
    duration_days: int | None = Field(default=None, ge=0)
    minimum_days: int | None = Field(default=None, ge=0)
    state: State
    code: TrialFindingCode


class RuleResult(StrictModel):
    """Evidence outcome of a single evaluated policy node."""

    rule_id: str
    state: State
    reason: str
    findings: list[TrialFinding] = Field(default_factory=list)


class AuditVerdict(StrictModel):
    """Readiness outcome, not a payer authorization or treatment recommendation."""

    policy_id: str
    policy_version: str
    status: Literal["ready", "not_ready", "insufficient_data", "invalid"]
    results: list[RuleResult] = Field(default_factory=list)
    diagnostics: list[ValidationIssue] = Field(default_factory=list)
