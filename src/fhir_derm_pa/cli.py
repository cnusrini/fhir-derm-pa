# SPDX-License-Identifier: Apache-2.0
"""JSON-in/JSON-out CLI. Errors and non-ready verdicts have nonzero exit codes."""

import json
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic import ValidationError
from rich.console import Console

from .anonymizer import anonymize_bundle
from .builder import BundleBuilder
from .exceptions import DermPAError
from .models import ClinicalCaseInput, FHIRVersion
from .step_therapy import PolicyEngine
from .validator import SemanticValidator

app = typer.Typer(help="Offline FHIR dermatology readiness tools.", no_args_is_help=True)
error_console = Console(stderr=True)


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Input must be a JSON object")
        return value
    except (OSError, ValueError) as exc:
        raise DermPAError("Unable to read a JSON object from input file") from exc


def _version(value: str) -> FHIRVersion:
    if value not in ("R4", "R5"):
        raise DermPAError("--fhir-version must be R4 or R5")
    return "R4" if value == "R4" else "R5"


def _emit(value: dict[str, Any], output: Path | None) -> None:
    rendered = json.dumps(value, indent=2, allow_nan=False) + "\n"
    if output is None:
        typer.echo(rendered, nl=False)
    else:
        output.write_text(rendered, encoding="utf-8")


def _fail(exc: Exception) -> None:
    # Pydantic errors can contain PHI; never echo raw input or validation exceptions.
    message = (
        "Invalid clinical input; check documented schema"
        if isinstance(exc, ValidationError)
        else str(exc)
    )
    error_console.print("Error: " + message, markup=False)
    raise typer.Exit(2)


@app.command("build-bundle")
def build_bundle(
    input_path: Path,
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    fhir_version: str = "R4",
    message: bool = False,
    pas_stubs: bool = False,
) -> None:
    """Compile a normalized clinical-case JSON file into a FHIR Bundle."""
    try:
        case = ClinicalCaseInput.model_validate_json(json.dumps(_read(input_path)))
        bundle = BundleBuilder(_version(fhir_version)).build(
            case, "message" if message else "collection", pas_stubs
        )
        _emit(bundle, output)
    except (DermPAError, ValidationError, OSError) as exc:
        _fail(exc)


@app.command()
def validate(
    input_path: Path,
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    fhir_version: str = "R4",
) -> None:
    """Print a structural and semantic ValidationReport (exit 1 when invalid)."""
    try:
        report = SemanticValidator(_version(fhir_version)).validate(_read(input_path))
        _emit(report.as_dict(), output)
        if not report.valid:
            raise typer.Exit(1)
    except (DermPAError, OSError) as exc:
        _fail(exc)


@app.command("evaluate-policy")
def evaluate_policy(
    input_path: Path,
    policy: Annotated[Path, typer.Option("--policy", "-p")],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    fhir_version: str = "R4",
) -> None:
    """Evaluate a validated bundle; exit 1 for every outcome other than ready."""
    try:
        engine = PolicyEngine.from_yaml(policy)
        verdict = engine.evaluate_bundle(
            _read(input_path), SemanticValidator(_version(fhir_version))
        )
        _emit(verdict.model_dump(mode="json"), output)
        if verdict.status != "ready":
            raise typer.Exit(1)
    except (DermPAError, OSError) as exc:
        _fail(exc)


@app.command()
def anonymize(
    input_path: Path,
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    fhir_version: str = "R4",
) -> None:
    """Export a conservative clinical projection for human privacy review."""
    try:
        _emit(anonymize_bundle(_read(input_path), _version(fhir_version)), output)
    except (DermPAError, OSError) as exc:
        _fail(exc)
