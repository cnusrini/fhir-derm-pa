# YAML policy authoring

Policies are **illustrative** prerequisite graphs, not payer rules or clinical
practice guidelines. Every graph has an ID, version, description, root and named
rules. `illustrative` must be true. Optional `requested_rxnorm` limits request scope;
when omitted, the graph checks evidence prerequisites across requested therapies.

```yaml
id: illustrative_example
version: "1"
description: "Invented test policy"
illustrative: true
root: eligible
rules:
  eligible:
    kind: all
    children: [severity, topical]
  severity:
    kind: severity
    metric: BSA
    minimum: 10.0
    max_age_days: 180
  topical:
    kind: trial
    therapy_class: topical_corticosteroid
    min_days: 28
    min_count: 1
    outcomes: [failure, intolerance]
```

| Kind | Required predicate | Optional fields |
| --- | --- | --- |
| all / any | Nonempty children node IDs | None |
| diagnosis | system, nonempty codes | None |
| severity | metric, minimum | max_age_days |
| trial | therapy_class | min_days (0), min_count (1), outcomes (failure/intolerance), max_age_days |

Unknown fields, incompatible predicates, missing nodes, cycles, unreachable nodes,
duplicate YAML keys, anchors/aliases and Python object tags are rejected. Files
are limited to 128 KiB, graphs to 128 nodes. YAML is loaded with `safe_load`; the
engine never evaluates expressions. IDs and graph versions are included in results.

Every rule returns `pass`, `fail` or `unknown`. `all` fails if any child fails,
otherwise is unknown if any child is unknown. `any` passes if any child passes,
otherwise is unknown if any child is unknown. All nodes are evaluated for audit
results; shared nodes run once.

Severity rules use the latest dated measurement of that metric on or before the
case `as_of` date. Conflicting values on the latest day or evidence older than
`max_age_days` yield unknown. A fresh observed value below the threshold fails.

Diagnosis rules inspect only confirmed normalized assertions. Imported Conditions
must additionally be explicitly active with canonical status systems; missing,
unconfirmed, refuted, entered-in-error or conflicting statuses are ignored with
warnings. The builder emits explicit verification status; normalized inputs default
to confirmed as a caller assertion. Use `any` with separate diagnosis nodes for
reviewed SNOMED/ICD alternatives, as in the shipped policies. Code syntax is checked,
but code existence and clinical appropriateness remain the policy author's responsibility.

Trial rules count distinct RxNorm medications in the asserted class with a
qualifying outcome and elapsed duration. Repeated entries for one medication do
not satisfy a multi-medication count. Optional `max_age_days` measures elapsed days
from trial **end** to case `as_of`; the limit is inclusive. Without it, no trial
age restriction is imposed. The shipped examples explicitly use 365 days.

Fewer distinct recent trial records than `min_count` yields unknown, consistently
for zero, one or duplicate records. Unknown outcomes also yield unknown. If enough
distinct records exist but their known outcomes/durations do not qualify, the node
fails. Stale records are excluded before counting. There is no inference of
adherence or actual potency. These states distinguish missing evidence from
explicitly nonqualifying evidence; they do not claim complete medication history.

Valid chart records outside the policy's predicates are ignored with warnings.
Structural FHIR errors, unresolved references, ambiguous patients/orders and
`doNotPerform: true` orders still block readiness. Labs without a reviewed lab
predicate do not satisfy screening requirements merely by being present.

| Root state / condition | Verdict |
| --- | --- |
| pass | ready |
| fail | not_ready |
| unknown | insufficient_data |
| Invalid bundle or unusable dated normalization evidence | invalid |

Use `PolicyEngine.evaluate(case)` for trusted normalized inputs, or
`evaluate_bundle(bundle, validator)` to validate imported HL7® FHIR® evidence.
The shipped psoriasis and atopic dermatitis policies have invented thresholds;
never use them as a replacement for a payer's reviewed, dated policy.
