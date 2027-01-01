# fhir-derm-pa — Business Requirements

## 1. Business purpose

Dermatology clinics and specialty pharmacy teams need to identify incomplete or
inconsistent prior-authorization evidence before sending a medication request to
an insurer. Missing severity measurements, unclear treatment histories and coding
errors can lead to repeated chart review, avoidable resubmissions and delays in
access to treatment.

The business needs a local readiness check that helps staff understand what is
supported by the patient's record, what still needs attention and what has not
been verified. Relevant clinical information should also be available in a
structured form that an approved downstream workflow can use.

These requirements describe business expectations. They do not state that every
capability is available in the initial release. Current availability and
integration limitations are explained in the [README](README.md).

## 2. Intended users and their needs

| User | Business need |
| --- | --- |
| Dermatologist | Understand which clinical facts need documentation before a specialty medication request proceeds. |
| Nurse or prior-authorization coordinator | Identify missing evidence, resolve chart gaps and avoid submitting an incomplete request. |
| Specialty pharmacy team | Review documented diagnoses, requested medication and prior treatment outcomes consistently. |
| Clinical policy reviewer | Confirm that each readiness check reflects the intended policy and distinguish examples from approved requirements. |
| Clinic manager | Understand where rework occurs and assess whether readiness checks improve the preparation process. |
| Privacy reviewer | Assess whether a proposed information-sharing copy contains identifying or unnecessary patient information. |

Nontechnical users should be able to understand the purpose, findings and limits
of a readiness report without reading software code.

## 3. Desired business outcomes

- Identify missing or conflicting evidence while staff can still correct the record.
- Reduce avoidable preparation errors and repeated requests for chart information.
- Apply the same agreed policy consistently to equivalent patient evidence.
- Make every readiness finding understandable and traceable to its supporting facts.
- Keep patient information within the clinic's approved local environment during checks.
- Support structured information exchange with approved partner workflows.
- Demonstrate and evaluate the process using entirely invented patient examples.

These are intended outcomes, not claims of measured improvements. Clinical,
operational and privacy review are required before live use.

## 4. Scope

### Initial evaluation scope

The initial evaluation focuses on psoriasis and atopic dermatitis examples using
structured diagnoses, severity measurements, completed treatment trials and a
requested medication. It covers readiness findings, supported coding and data
quality checks, preparation of structured clinical records, and copies intended
for privacy review.

Example policies and patient records are for demonstration. A clinical policy
reviewer must approve the applicable requirements and their interpretation before
any real-world use. The service must make unsupported or unverified checks visible.

### Future business needs

The following capabilities require separate definition, implementation and review:

- Direct use within an EMR prescribing screen, including a readiness badge.
- Laboratory prerequisites, including test-result interpretation and screening recency.
- Automatic completion of insurer questionnaires and supporting forms.
- Direct electronic transmission to an insurer or authorization service.
- Additional indications, medications and reviewed policy examples.
- A browser interface for staff who do not use technical tools.

### Decision boundaries

A readiness finding is not an insurer approval, a coverage guarantee, a treatment
recommendation or permission to prescribe. Readiness checks must not replace
clinical judgment or claim to verify requirements outside their declared scope.
A privacy-review copy must not be described as automatically safe to share.

## 5. Business requirements

### BR-01 — Keep the patient's evidence together

The service must associate each assessment with one patient's supplied record and
one requested medication. Diagnoses, severity measurements and treatment histories
must remain linked to that patient. Evidence from different patients must not be
combined into a single readiness finding.

### BR-02 — Use an explicit assessment date

The assessment must state the date against which evidence is evaluated. Future-dated
facts must not qualify as completed evidence. Repeating an assessment with the same
facts, policy and assessment date must produce the same business outcome.

### BR-03 — Assess diagnosis and severity evidence

The service must check whether the documented diagnosis and supported severity
measurements meet the configured prerequisites. Examples of severity measures
include affected body surface area, PASI, EASI and IGA.

Measurements must include sufficient context to identify the scale, value, unit
and measurement date. Unsupported scales, implausible values or inconsistent
units must be flagged rather than silently accepted or interpreted as satisfied.

### BR-04 — Assess prior treatment evidence

When a policy requires prior treatment, the assessment must consider the treatment
identity, asserted treatment class, start and end dates, duration and documented
outcome. Failure, intolerance, success and an unknown outcome must remain distinct.
The record must distinguish why treatment was stopped or could not be started:
insufficient response, intolerance, contraindication and non-dispensing/non-use.
A prescription that was never obtained or started must not count as a treatment
failure or completed trial. Missing reasons must identify the affected treatment.
Any short-trial exception or contraindication bypass must be explicitly permitted
by the selected policy and visible to the reviewer; it must not silently become
a completed treatment trial. Optional narrative detail must not substitute for
the documented reason category.

A requirement for multiple treatments must count distinct medications. Duplicate
records for one medication must not satisfy a multiple-medication requirement.
The duration convention must be clear to reviewers; the initial evaluation uses
elapsed days between the start and end dates, excluding the end date.

The service must not infer adherence, failure or medication potency from missing
information. Where class information has not been independently checked, that
limitation must be visible.

### BR-05 — Apply the selected policy consistently

The assessment must identify the policy and its version. It must support situations
where all prerequisites are required and situations where one of several
alternatives is sufficient. Requested medications outside a policy's declared
scope must not be reported as ready under that policy.

Ambiguous, contradictory or unusable policy definitions must be rejected for
review. Example thresholds must not be presented as an insurer's actual policy.

### BR-06 — Handle missing, stale and conflicting evidence explicitly

Missing evidence must not count as a satisfied prerequisite. The assessment must
also distinguish missing information from evidence that clearly fails a condition.

For severity checks, the latest eligible measurement must be used. Conflicting
values on the same latest date, or evidence older than the configured recency
limit, must be reported as insufficient evidence. An earlier favorable measurement
must not override a later eligible measurement that fails the condition.

### BR-07 — Communicate a clear readiness outcome

Each assessment must distinguish the following outcomes:

| Outcome | Business meaning |
| --- | --- |
| Ready | All prerequisites in the selected assessment are satisfied by the supplied evidence. |
| Not ready | Available evidence shows that one or more required conditions are not satisfied. |
| Insufficient information | Missing, stale, conflicting or unresolved evidence prevents a conclusion. |
| Assessment cannot be completed | The supplied record is invalid, unsupported or lacks information necessary for a reliable assessment. |

A ready outcome must retain any warnings about unverified information. It must
never imply that all possible insurer submission requirements have been checked.

### BR-08 — Explain findings for review and follow-up

The report must identify the policy version, the checks performed, their outcomes
and the reasons staff need to review them. Business users should be able to
understand which prerequisite needs attention and whether to correct a record,
obtain evidence or seek policy review.

Findings must be available for retention alongside the clinic's assessment record.
A changed outcome must be explainable by changed evidence, policy or assessment
date. The service must not imply that a staff member has completed a correction
merely because a report was generated.

### BR-09 — Make coding checks and their limits visible

The assessment must identify supported issues with medication, diagnosis and
severity coding and measurement units. It must distinguish basic data-format
checks from confirmation against an approved terminology source.

Unverified medication status, unsupported diagnoses or unreviewed measurement
mappings must not be presented as confirmed clinical facts. The service must
state the scope and limitations of any terminology information used for a check.

### BR-10 — Prepare clinical information for downstream use

The service must prepare linked clinical information covering the patient,
diagnoses, severity, prior treatments and requested medication in an
industry-recognized structured healthcare format. HL7 FHIR R4 and R5 are the
exchange standards needed for the initial integration context.

The prepared information must be checked for supported structural and content
requirements. Creating a structured record must not be represented as successful
insurer submission or proof that a partner's complete submission requirements
have been met.

### BR-11 — Protect patient information during local assessment

Clinical preparation and readiness checks must run within the approved local
environment without sending patient information to external cloud APIs or online
terminology services. Any future outbound submission must be a separately
approved workflow with an identified recipient and purpose.

Public demonstrations, examples and shared issue reports must use entirely
invented patient information. Operational error messages must not unnecessarily
disclose patient details.

### BR-12 — Support privacy review without changing the source record

The service must support preparation of a reduced-information copy for human
privacy review. The original record must remain unchanged. Identifiers, dates,
free text and unsupported content must be excluded from that copy rather than
assumed safe.

The reviewer must be told what information was removed, what coded clinical
information remains and how those omissions affect further use. Removing dates
and treatment details can make the copy unsuitable for another readiness check.
The service must not guarantee that remaining information cannot identify a
person or that sharing is automatically compliant with privacy requirements.

### BR-13 — Provide understandable examples and guidance

Business users must have plain-language explanations of the workflow, sample
findings and the meaning of each outcome. Examples must include complete,
incomplete and invalid records. Guidance must distinguish available capabilities
from proposed integrations and illustrative policies from reviewed requirements.

## 6. Illustrative business journey

A clinic is preparing a specialty medication request for an invented patient with
plaque psoriasis. For this example only, its reviewed policy requires diagnosis
evidence, a qualifying severity measurement and documented failure of two distinct
prior treatments for a minimum duration.

1. The coordinator gathers the diagnosis, latest severity measurement, prior
   treatments and requested medication from the patient's record.
2. The clinic selects the policy and assessment date.
3. The assessment checks the supported prerequisites and identifies any failed,
   missing, stale or conflicting evidence.
4. Staff review the findings and correct or supplement the source record where
   appropriate, without inventing a clinical fact to satisfy a condition.
5. The assessment is repeated against the updated evidence. Satisfied configured
   prerequisites produce a ready outcome, while remaining warnings stay visible.
6. The clinic follows its separately approved review and submission process.

This example specifies a preparation workflow, not a universal coverage policy.
Any additional requirement, such as a laboratory screening result, must be
explicitly supported and reviewed before it can be assessed.

## 7. Business acceptance criteria

Business acceptance must use agreed, entirely invented scenarios. Each scenario
must identify its policy, assessment date, evidence and expected outcome.

| Scenario | Expected result |
| --- | --- |
| All configured prerequisites have sufficient qualifying evidence | Ready, with any unverified-information warnings retained. |
| A required severity measurement is absent | Insufficient information; the missing prerequisite is identified. |
| The latest eligible severity measurement is below the required threshold | Not ready; an older favorable measurement does not override it. |
| The latest severity evidence is stale or has conflicting same-day values | Insufficient information; recency or conflict is explained. |
| A policy needs two treatments, but the same medication appears twice | The two-treatment prerequisite is not satisfied. |
| A treatment is too short or has a nonqualifying documented outcome | That treatment does not count as a qualifying trial. |
| The outcome of a required treatment trial is unresolved | The trial is not treated as a documented failure or intolerance. |
| The request falls outside the selected policy's scope | The request is not reported as ready under that policy. |
| Dates, patient links or required measurements are invalid | Assessment cannot be completed; invalid evidence is flagged. |
| Terminology status or a supported mapping has not been independently verified | The limitation remains visible and no verification claim is made. |
| Equivalent evidence is reassessed under the same policy version and date | The business outcome is reproducible. |
| A reduced-information copy is prepared | The source is unchanged, excluded information is absent, and limitations are disclosed for privacy review. |
| A report is reviewed by the intended nontechnical user | The user can explain the outcome and the next appropriate review action. |
| Assessment occurs without an external network connection | Supported local checks complete without transmitting patient information. |

## 8. Business evaluation measures

Before a live pilot, the clinic must agree on a baseline, target and review method
for the outcomes it wants to assess. Candidate measures include:

- Requests returned because required chart evidence was missing or inconsistent.
- Staff time spent gathering, reviewing and correcting preparation evidence.
- Time between identifying a missing item and resolving it in the chart.
- Readiness findings that reviewers can trace to the applicable prerequisite.
- Reports that intended users can interpret without technical assistance.
- Differences between automated findings and independent policy review.

No reduction in turnaround time, financial savings, insurer acceptance rate or
subsecond response-time target is claimed without an agreed measurement and
supporting evidence.

## 9. Ownership and approval

Clinical policy reviewers approve the policy content and its interpretation.
Clinical staff remain responsible for the underlying chart facts and treatment
decisions. Privacy reviewers decide whether an information-sharing copy is
appropriate for its intended use. Clinic management approves the operational
workflow and pilot success measures.

Changes to supported evidence, policy meaning, report interpretation, information
sharing or external integration require review by the relevant business owners
before use. Software readiness does not replace their approval.

## 10. Business glossary

| Term | Meaning in this document |
| --- | --- |
| Prior authorization | An insurer's review process for a requested treatment or service. |
| Readiness check | A review of supplied evidence against selected prerequisites before submission. |
| Step therapy | A policy requirement to document specified prior treatments before a requested therapy is considered. |
| BSA | The percentage of body surface area affected by the condition. |
| PASI | Psoriasis Area and Severity Index, a measure used to describe psoriasis severity. |
| EASI | Eczema Area and Severity Index, a measure used to describe eczema severity. |
| IGA | Investigator Global Assessment; the supported scale must be identified for each assessment. |
| EMR | The clinic's electronic medical record system. |
| FHIR | A healthcare information exchange standard used to organize clinical records for interoperability. |
| Terminology verification | Checking a clinical code or measurement mapping against the approved source within the declared scope. |
| Synthetic example | An entirely invented record used for demonstration or evaluation. |
