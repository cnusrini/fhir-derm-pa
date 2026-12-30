# SPDX-License-Identifier: Apache-2.0
"""Installed synthetic examples and illustrative policies; no checkout required."""

from importlib import resources
from importlib.abc import Traversable
from pathlib import Path

from .models import ClinicalCaseInput

EXAMPLES = {
    "psoriasis": ("synthetic_psoriasis_case.json", "psoriasis_il17_il23_step_therapy.yaml"),
    "atopic_derm": (
        "synthetic_atopic_derm_case.json",
        "atopic_dermatitis_biologic_step_therapy.yaml",
    ),
}


def _example_resource(name: str, policy: bool = False) -> Traversable:
    if name not in EXAMPLES:
        raise ValueError("Supported synthetic examples: psoriasis, atopic_derm")
    filename = EXAMPLES[name][1 if policy else 0]
    folder = "policies" if policy else "examples"
    installed = resources.files("fhir_derm_pa").joinpath("data").joinpath(folder).joinpath(filename)
    if installed.is_file():
        return installed
    # Editable source installs keep a single canonical copy in the checkout.
    root = Path(__file__).resolve().parents[2]
    return root / ("policies" if policy else "data/sample") / filename


def load_example_case(name: str = "psoriasis") -> ClinicalCaseInput:
    """Load an invented normalized case bundled with the installed distribution."""
    return ClinicalCaseInput.model_validate_json(
        _example_resource(name).read_text(encoding="utf-8")
    )
