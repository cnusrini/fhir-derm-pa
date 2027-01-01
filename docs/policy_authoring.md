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
| trial | therapy_class | min_days (0), min_count (1), outcomes (failure/intolerance), max_age_days, intolerance_min_days, allow_contraindication (false) |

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

## Coded discontinuation evidence (development)

Available on source `main` (0.1.1.dev0), after the published v0.1.0 release.
Reason codes are local library codes, not asserted SNOMED/LOINC equivalences.

| Code | Meaning | Evaluation |
| --- | --- | --- |
| `failed` | Actual exposure with insufficient response | Must meet `min_days` and accepted outcomes |
| `not_tolerated` | Actual exposure ended for intolerance | Uses explicit `intolerance_min_days`, otherwise `min_days` |
| `contraindicated` | Documented inability to use therapy | Bypasses one medication prerequisite only if `allow_contraindication: true` |
| `never_dispensed` | Prescribed but not dispensed/started | Never qualifies or counts as exposure, even with zero minimum days |
| Missing reason and unknown outcome | No reason established | `unknown` finding naming that medication |

A short intolerance trial is not accepted automatically. For example, this
**invented** rule explicitly accepts early intolerance but no contraindication bypass:

```yaml
kind: trial
therapy_class: topical_corticosteroid
min_days: 28
intolerance_min_days: 0
min_count: 1
outcomes: [failure, intolerance]
allow_contraindication: false
max_age_days: 365
```

For a separately reviewed calcineurin-inhibitor prerequisite, an author can set
`therapy_class: topical_calcineurin_inhibitor` and `allow_contraindication: true`.
A contraindication supplies one explicitly reported bypass, not a completed trial
or an automatic waiver of the whole graph. Distinct medication counting still
applies. These switches do not establish that any real payer accepts an exception,
or clinically verify the asserted adverse effect/contraindication.

Both shipped illustrative policies explicitly opt into a zero-day intolerance
minimum and leave contraindication bypass disabled. The global default retains
`min_days` for intolerance and disables bypasses. Policy authors must review and
version any change in these interpretations.

### Dates, notes and compatibility

`start`/`end` are actual exposure dates, supplied together. Failed/intolerant
trials and known successful legacy outcomes require both dates. A never-dispensed
record must not have exposure dates. A contraindication or an unknown history
record may have no exposure dates. No zero-day trial is invented for non-use.

Optional `documented_on` dates the reason assertion. Recency uses trial end for
actual exposure, and `documented_on` for contraindication/non-use evidence. A
required but missing recency date yields unknown; dates after case `as_of` are
invalid. Contraindication records may retain prior exposure dates, but those dates
do not replace the documentation date used to assess the contraindication's recency.

Optional `discontinuation_note` on normalized inputs is limited to 2,000 characters
and is carried in FHIR Annotation. Imported notes are structurally checked but
not copied into readiness facts, parsed into a reason or echoed in findings. The privacy
projection drops notes and reason extensions; it cannot preserve readiness or
serve as a complete treatment-history audit. R4 non-use status is retained.

Legacy `outcome: failure` maps exactly to `failed`, and `outcome: intolerance`
maps exactly to `not_tolerated`. Imported legacy bundles receive a
`legacy-trial-outcome` warning. `success` is retained as a known nonqualifying
outcome under the default rules; an explicit legacy success policy still works.
`unknown` is never promoted to a positive step, even if listed in `outcomes`.
Conflicting reason/outcome pairs, non-use with invented exposure dates and unknown
reason codes are invalid. Extending the vocabulary requires a supported code and
explicit evaluation semantics; arbitrary custom codes are not treated as failure.

### Synthetic acceptance cases and findings

The installed package and repository include `discontinuation_cases.json`. Each
case overlays the baseline psoriasis example and modifies the illustrative
`topical` rule through its `rule_options` object.

| Case | Supplied history | Expected verdict |
| --- | --- | --- |
| A | Eight weeks, `failed` | `ready`; completed trial |
| B | One week, `not_tolerated`, explicit short-trial exception | `ready`; 7 days and exception reported |
| C | `never_dispensed`, no exposure | `insufficient_data`; actual treatment trial missing |
| D | Calcineurin inhibitor `contraindicated`, explicit bypass allowed | `ready`; zero trials, one bypass |
| E | Two drugs required; first failed, second reason missing | `insufficient_data`; missing reason names the second medication |

`RuleResult.findings` contains coded findings with RxNorm medication, reason,
exposure duration (null for non-use), policy minimum, state and finding code. It
contains no free-text note. Case E includes this finding for the second therapy:

```json
{
  "rxnorm": "5492",
  "discontinuation_reason": null,
  "duration_days": 56,
  "minimum_days": null,
  "state": "unknown",
  "code": "missing_discontinuation_reason"
}
```

A `contraindication_bypass` finding is separate from `qualified_trial` and
`intolerance_exception`. Never-dispensed and undated non-use records do not count
as documented completed trial history when assessing shortages.
