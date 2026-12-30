# SPDX-License-Identifier: Apache-2.0
"""Bundled resources work in an editable checkout and an installed package."""

import pytest

from fhir_derm_pa import PolicyEngine, examples, load_example_case


@pytest.mark.parametrize("name", ["psoriasis", "atopic_derm"])
def test_bundled_examples(name):
    assert PolicyEngine.builtin(name).evaluate(load_example_case(name)).status == "ready"


@pytest.mark.parametrize("loader", [load_example_case, PolicyEngine.builtin])
def test_unknown_example(loader):
    with pytest.raises(ValueError, match="Supported synthetic examples"):
        loader("../../private")


def test_installed_resource_selection(tmp_path, monkeypatch):
    target = tmp_path / "data/examples"
    target.mkdir(parents=True)
    source = examples._example_resource("psoriasis").read_text(encoding="utf-8")
    (target / "synthetic_psoriasis_case.json").write_text(source)
    monkeypatch.setattr(examples.resources, "files", lambda package: tmp_path)
    assert load_example_case().requested_therapy.rxnorm == "1599788"
