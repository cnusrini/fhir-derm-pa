# SPDX-License-Identifier: Apache-2.0
"""Rebuild committed, entirely invented examples without any network access."""

import json
from pathlib import Path

from fhir_derm_pa import BundleBuilder, ClinicalCaseInput

root = Path(__file__).resolve().parents[1]
for name in ("psoriasis", "atopic_derm"):
    case = ClinicalCaseInput.model_validate_json(
        (root / f"data/sample/synthetic_{name}_case.json").read_text()
    )
    for version in ("R4", "R5"):
        suffix = "" if version == "R4" else "_r5"
        bundle = BundleBuilder(version).build(case)
        (root / f"data/sample/synthetic_{name}_bundle{suffix}.json").write_text(
            json.dumps(bundle, indent=2) + "\n"
        )
