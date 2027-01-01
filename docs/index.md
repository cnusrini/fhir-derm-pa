# fhir-derm-pa

**Offline preparation and review of dermatology prior-authorization evidence.**
Build linked HL7® FHIR® R4/R5 bundles from normalized facts, check supported
bindings and evaluate illustrative step-therapy graphs.

Install the published wheel (Python 3.10–3.12), without cloning the repository:

```bash
python -m pip install https://github.com/cnusrini/fhir-derm-pa/releases/download/v0.1.0/fhir_derm_pa-0.1.0-py3-none-any.whl
```

PyPI publication is planned for v0.2.0. Installation downloads dependencies;
subsequent execution is offline. The wheel contains these synthetic cases and
illustrative policies, so this example works from any directory:

```python
from fhir_derm_pa import BundleBuilder, PolicyEngine, load_example_case

case = load_example_case("psoriasis")
bundle = BundleBuilder("R4").build(case)
verdict = PolicyEngine.builtin("psoriasis").evaluate_bundle(bundle)
print(verdict.status)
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

## Development: coded discontinuation evidence

Source `main` (0.1.1.dev0) adds explicit reasons for failure, intolerance,
contraindication and non-dispensing, plus medication-specific findings and
policy-controlled exceptions. See [policy authoring](policy_authoring.md#coded-discontinuation-evidence-development).
Install from source to use these unreleased features; the release wheel above is
v0.1.0. The five pharmacy examples are synthetic, not evidence of payer acceptance.
