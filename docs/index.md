# fhir-derm-pa

**Offline preparation and review of dermatology prior-authorization evidence.**
Build linked HL7® FHIR® R4/R5 bundles from normalized facts, check supported
bindings and evaluate illustrative step-therapy graphs.

Install from a cloned checkout with Python 3.10–3.12:

```bash
python -m pip install -e .
```

PyPI publication is planned for v0.2.0. Installation downloads dependencies;
subsequent execution is offline. Run this five-line example from the checkout:

```python
from pathlib import Path
from fhir_derm_pa import BundleBuilder, ClinicalCaseInput, PolicyEngine

case = ClinicalCaseInput.model_validate_json(
    Path("data/sample/synthetic_psoriasis_case.json").read_text()
)
bundle = BundleBuilder("R4").build(case)
print(
    PolicyEngine.from_yaml("policies/psoriasis_il17_il23_step_therapy.yaml")
    .evaluate_bundle(bundle)
    .status
)
```

Expected output is `ready`. Example data, doses and policies are invented.
Results are readiness diagnostics, not payer decisions or treatment advice.

```mermaid
flowchart LR
  A[Normalized clinical facts] --> B[Version-specific bundle builder]
  B --> C[Offline structural validation]
  C --> D[Terminology and evidence checks]
  D --> E[YAML policy graph]
  E --> F[Readiness verdict and diagnostics]
  D --> G[Conservative privacy export]
```

Use `fhir-derm-pa --help` for commands. JSON reports go to stdout or `--output`.
Exit `0` means success/ready, `1` an invalid or non-ready report, `2` an input,
configuration or I/O error. All paths are local. No endpoint calls occur.

The [repository](https://github.com/cnusrini/fhir-derm-pa) includes synthetic
case inputs and committed R4/R5 bundles, policy templates and offline tests.
HL7 and FHIR are trademarks of Health Level Seven International; use does not
constitute endorsement.
