# SPDX-License-Identifier: Apache-2.0
"""Offline benchmark for compilation, validation and policy evaluation.

Timings are environment-specific measurements, not a latency guarantee. The
script uses only committed synthetic inputs and performs no network calls.

Reported operations:
- build: BundleBuilder.build(case). The public builder runs its own semantic
  validation on the output, so validation is included in this label.
- validate: SemanticValidator.validate(bundle) on the committed sample bundle.
- policy: PolicyEngine.evaluate(case) on the parsed normalized case (policy
  graph only; no bundle validation or normalization).
- end_to_end: BundleBuilder.build(case) followed by
  PolicyEngine.evaluate_bundle(bundle, SemanticValidator(version)). The builder
  validates once and evaluate_bundle validates again before normalizing and
  evaluating, so this explicitly defined path includes validation twice.

Each operation is measured once for its first call in this process, then after
the requested warm-up calls for the repeated samples. Shared module caches
warmed by earlier operations (for example the bundled R4 schema) stay warm.
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import statistics
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from fhir_derm_pa import (
    AuditVerdict,
    BundleBuilder,
    ClinicalCaseInput,
    PolicyEngine,
    SemanticValidator,
    ValidationReport,
    __version__,
)

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "sample"
POLICIES = ROOT / "policies"
VERSIONS = ("R4", "R5")
METRICS = ("build", "validate", "policy", "end_to_end")
INPUTS = (
    (
        "psoriasis",
        "synthetic_psoriasis_case.json",
        "synthetic_psoriasis_bundle.json",
        "psoriasis_il17_il23_step_therapy.yaml",
    ),
    (
        "atopic_derm",
        "synthetic_atopic_derm_case.json",
        "synthetic_atopic_derm_bundle.json",
        "atopic_dermatitis_biologic_step_therapy.yaml",
    ),
)

DEFINITIONS = {
    "build": "BundleBuilder.build(case); includes the builder's internal validation.",
    "validate": "SemanticValidator.validate(bundle) on the committed sample bundle.",
    "policy": "PolicyEngine.evaluate(case); policy graph only, no validation.",
    "end_to_end": (
        "BundleBuilder.build(case) then PolicyEngine.evaluate_bundle(bundle, new validator); "
        "includes validation twice."
    ),
}


def _time_ms(operation: Callable[[], object]) -> float:
    start = time.perf_counter_ns()
    operation()
    return (time.perf_counter_ns() - start) / 1_000_000


def percentile_ms(samples: Sequence[float], percentile: float) -> float:
    """Return the nearest-rank percentile of sorted samples."""
    if not samples:
        raise ValueError("samples must not be empty")
    if not 0 < percentile <= 100:
        raise ValueError("percentile must be in (0, 100]")
    ordered = sorted(samples)
    rank = max(1, math.ceil(percentile / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def measure(
    operation: Callable[[], object], iterations: int, warmup: int, percentile: float
) -> dict[str, float | int]:
    """Measure the first call, then warmed repeated calls for one operation."""
    if iterations < 1 or warmup < 0:
        raise ValueError("iterations must be >= 1 and warmup >= 0")
    first_call = _time_ms(operation)
    for _ in range(warmup):
        operation()
    samples = [_time_ms(operation) for _ in range(iterations)]
    return {
        "iterations": iterations,
        "first_call_ms": round(first_call, 3),
        "median_ms": round(statistics.median(samples), 3),
        "percentile": percentile,
        "percentile_ms": round(percentile_ms(samples, percentile), 3),
    }


def _bundle_file(version: str, r4_filename: str) -> str:
    """Select the committed fixture for the requested FHIR release."""
    return r4_filename if version == "R4" else f"{Path(r4_filename).stem}_r5.json"


def _operations(version: str, name: str) -> dict[str, Callable[[], object]]:
    _, case_file, bundle_file, policy_file = next(row for row in INPUTS if row[0] == name)
    case = ClinicalCaseInput.model_validate_json((SAMPLES / case_file).read_text(encoding="utf-8"))
    bundle = json.loads((SAMPLES / _bundle_file(version, bundle_file)).read_text(encoding="utf-8"))
    builder = BundleBuilder(version)
    validator = SemanticValidator(version)
    engine = PolicyEngine.from_yaml(POLICIES / policy_file)

    def validate() -> ValidationReport:
        report = validator.validate(bundle)
        if not report.valid:
            raise ValueError(f"{version} / {name}: committed bundle failed validation")
        return report

    def end_to_end() -> AuditVerdict:
        verdict = engine.evaluate_bundle(builder.build(case), SemanticValidator(version))
        if verdict.status == "invalid":
            raise ValueError(f"{version} / {name}: end-to-end evaluation returned invalid")
        return verdict

    return {
        "build": lambda: builder.build(case),
        "validate": validate,
        "policy": lambda: engine.evaluate(case),
        "end_to_end": end_to_end,
    }


def run_benchmark(
    iterations: int = 10, warmup: int = 2, percentile: float = 95.0
) -> dict[str, Any]:
    """Run every operation for both FHIR versions and both synthetic cases."""
    if iterations < 1:
        raise ValueError("iterations must be >= 1")
    if warmup < 0:
        raise ValueError("warmup must be >= 0")
    if not 0 < percentile <= 100:
        raise ValueError("percentile must be in (0, 100]")

    results: dict[str, dict[str, dict[str, dict[str, float | int]]]] = {}
    for version in VERSIONS:
        results[version] = {}
        for name, _, _, _ in INPUTS:
            operations = _operations(version, name)
            results[version][name] = {
                metric: measure(operations[metric], iterations, warmup, percentile)
                for metric in METRICS
            }

    return {
        "benchmark": "fhir-derm-pa pipeline",
        "note": (
            "Environment-specific measurements from committed synthetic inputs; "
            "not a latency guarantee."
        ),
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "package_version": __version__,
            "platform": platform.platform(),
        },
        "parameters": {
            "iterations": iterations,
            "warmup": warmup,
            "percentile": percentile,
            "percentile_method": "nearest-rank",
            "timer": "time.perf_counter_ns",
        },
        "inputs": {
            "cases": [f"data/sample/{row[1]}" for row in INPUTS],
            "bundles": {
                version: [f"data/sample/{_bundle_file(version, row[2])}" for row in INPUTS]
                for version in VERSIONS
            },
            "policies": [f"policies/{row[3]}" for row in INPUTS],
        },
        "definitions": DEFINITIONS,
        "results": results,
    }


def format_text(report: dict[str, Any]) -> str:
    """Render a compact, line-oriented table with one line per operation."""
    env = report["environment"]
    params = report["parameters"]
    label = f"p{params['percentile']:g}"
    lines = [
        "fhir-derm-pa pipeline benchmark",
        "Environment-specific measurements; not a latency guarantee.",
        f"python: {env['implementation']} {env['python']}",
        f"package: fhir_derm_pa {env['package_version']}",
        f"platform: {env['platform']}",
        (
            f"iterations: {params['iterations']} warmed (warm-up: {params['warmup']}), "
            f"percentile: {label} (nearest-rank), timer: {params['timer']}"
        ),
        "inputs: "
        + ", ".join(report["inputs"]["cases"])
        + " and "
        + ", ".join(report["inputs"]["policies"]),
    ]
    for version in VERSIONS:
        lines.append(f"{version} bundles: " + ", ".join(report["inputs"]["bundles"][version]))
    for version in VERSIONS:
        for name, _, _, _ in INPUTS:
            lines.append("")
            lines.append(f"{version} / {name}")
            for metric in METRICS:
                stats = report["results"][version][name][metric]
                lines.append(
                    f"  {metric:<10} first {stats['first_call_ms']:>9.3f} ms  "
                    f"median {stats['median_ms']:>9.3f} ms  "
                    f"{label} {stats['percentile_ms']:>9.3f} ms  "
                    f"(n={stats['iterations']})"
                )
    lines.append("")
    lines.append("Definitions:")
    for metric in METRICS:
        lines.append(f"  {metric}: {DEFINITIONS[metric]}")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--iterations", type=int, default=10, help="warmed samples per operation")
    parser.add_argument("--warmup", type=int, default=2, help="warm-up calls before sampling")
    parser.add_argument("--percentile", type=float, default=95.0, help="reported percentile")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    try:
        report = run_benchmark(args.iterations, args.warmup, args.percentile)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_text(report), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
