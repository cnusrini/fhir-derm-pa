# SPDX-License-Identifier: Apache-2.0
"""JSON output, file I/O, release selection and automation exit codes."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from fhir_derm_pa.cli import app

from .conftest import ROOT

runner = CliRunner()
CASE = str(ROOT / "data/sample/synthetic_psoriasis_case.json")
BUNDLE = str(ROOT / "data/sample/synthetic_psoriasis_bundle.json")
POLICY = str(ROOT / "policies/psoriasis_il17_il23_step_therapy.yaml")


@pytest.mark.parametrize("version", ["R4", "R5"])
def test_cli_round_trip(tmp_path, version):
    output = tmp_path / "bundle.json"
    result = runner.invoke(
        app,
        [
            "build-bundle",
            CASE,
            "-o",
            str(output),
            "--fhir-version",
            version,
            "--message",
            "--pas-stubs",
        ],
    )
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["validate", str(output), "--fhir-version", version])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["valid"]
    result = runner.invoke(
        app, ["evaluate-policy", str(output), "-p", POLICY, "--fhir-version", version]
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["status"] == "ready"
    result = runner.invoke(app, ["anonymize", str(output), "--fhir-version", version])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["resourceType"] == "Bundle"


def test_stdout_build():
    result = runner.invoke(app, ["build-bundle", CASE])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["type"] == "collection"


@pytest.mark.parametrize("command", ["validate", "anonymize", "build-bundle", "evaluate-policy"])
def test_bad_version(command):
    args = [command, CASE, "--fhir-version", "R4B"]
    if command == "evaluate-policy":
        args += ["-p", POLICY]
    result = runner.invoke(app, args)
    assert result.exit_code == 2
    assert "R4 or R5" in result.output


@pytest.mark.parametrize("contents", ["null", "[]", "{broken", '{"patient_id":"PRIVATE-SECRET"}'])
def test_bad_input(tmp_path, contents):
    path = tmp_path / "bad.json"
    path.write_text(contents)
    result = runner.invoke(app, ["build-bundle", str(path)])
    assert result.exit_code == 2
    assert "PRIVATE-SECRET" not in result.output


@pytest.mark.parametrize("command", ["validate", "anonymize", "build-bundle", "evaluate-policy"])
def test_missing_file(tmp_path, command):
    args = [command, str(tmp_path / "absent.json")]
    if command == "evaluate-policy":
        args += ["-p", POLICY]
    assert runner.invoke(app, args).exit_code == 2


@pytest.mark.parametrize("command", ["validate", "anonymize", "evaluate-policy"])
def test_invalid_bundle(tmp_path, command):
    path = tmp_path / "empty.json"
    path.write_text("{}")
    args = [command, str(path)]
    if command == "evaluate-policy":
        args += ["-p", POLICY]
    result = runner.invoke(app, args)
    assert result.exit_code == (2 if command == "anonymize" else 1)


def test_not_ready_bundle(tmp_path):
    value = json.loads(Path(CASE).read_text())
    value["prior_trials"][0].pop("discontinuation_reason", None)
    value["prior_trials"][0]["outcome"] = "success"
    path = tmp_path / "case.json"
    path.write_text(json.dumps(value))
    bundle = tmp_path / "bundle.json"
    assert runner.invoke(app, ["build-bundle", str(path), "-o", str(bundle)]).exit_code == 0
    result = runner.invoke(app, ["evaluate-policy", str(bundle), "-p", POLICY])
    assert result.exit_code == 1
    assert json.loads(result.stdout)["status"] == "not_ready"


@pytest.mark.parametrize("command", ["validate", "anonymize", "evaluate-policy", "build-bundle"])
def test_output_error(tmp_path, command):
    args = [
        command,
        CASE if command == "build-bundle" else BUNDLE,
        "-o",
        str(tmp_path / "missing" / "out.json"),
    ]
    if command == "evaluate-policy":
        args += ["-p", POLICY]
    assert runner.invoke(app, args).exit_code == 2


def test_bad_policy(tmp_path):
    result = runner.invoke(app, ["evaluate-policy", BUNDLE, "-p", str(tmp_path / "missing.yaml")])
    assert result.exit_code == 2


def test_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "build-bundle" in result.stdout
