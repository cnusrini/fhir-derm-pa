# SPDX-License-Identifier: Apache-2.0
"""Check license headers and reject leaked caches, local state and junk in archives."""

import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for directory in ("src", "tests", "scripts"):
    for path in (root / directory).rglob("*.py"):
        assert path.read_text(encoding="utf-8").startswith(
            "# SPDX-License-Identifier: Apache-2.0\n"
        ), f"Missing SPDX header: {path}"

if "--source-only" not in sys.argv:
    archives = list((root / "dist").glob("*.whl")) + list((root / "dist").glob("*.tar.gz"))
    assert len(archives) == 2, "Expected exactly a wheel and a source archive"
    for archive in archives:
        if archive.suffix == ".whl":
            with zipfile.ZipFile(archive) as handle:
                names = handle.namelist()
        else:
            with tarfile.open(archive) as handle:
                names = handle.getnames()
        for name in names:
            parts = Path(name).parts
            assert not any(
                p.startswith("._")
                or p
                in {
                    ".git",
                    ".venv",
                    ".DS_Store",
                    "__pycache__",
                    ".pytest_cache",
                    ".mypy_cache",
                    ".ruff_cache",
                }
                for p in parts
            ), f"Unexpected artifact: {name}"
            assert not name.endswith(".pyc"), f"Unexpected bytecode: {name}"
        assert any(n.endswith("schemas/r4.schema.json") for n in names), "Missing offline R4 schema"
        assert any(n.endswith("NOTICE") for n in names), "Missing third-party notice"
        assert any(n.endswith("psoriasis_il17_il23_step_therapy.yaml") for n in names), (
            "Missing psoriasis policy"
        )
        assert any(n.endswith("atopic_dermatitis_biologic_step_therapy.yaml") for n in names), (
            "Missing dermatitis policy"
        )
        assert any(n.endswith("synthetic_psoriasis_case.json") for n in names), (
            "Missing synthetic example"
        )
    wheel = next((root / "dist").glob("*.whl"))
    with tempfile.TemporaryDirectory() as temporary:
        installed = Path(temporary) / "installed"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--target",
                str(installed),
                str(wheel),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-c",
                """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import fhir_derm_pa
from fhir_derm_pa import BundleBuilder, PolicyEngine, SemanticValidator, load_example_case
assert Path(fhir_derm_pa.__file__).is_relative_to(Path(sys.argv[1]))
for name in ('psoriasis', 'atopic_derm'):
    for version in ('R4', 'R5'):
        bundle = BundleBuilder(version).build(load_example_case(name))
        verdict = PolicyEngine.builtin(name).evaluate_bundle(bundle, SemanticValidator(version))
        assert verdict.status == 'ready', verdict
print('Installed wheel quickstart passed outside checkout for both examples and FHIR versions')
""",
                str(installed),
            ],
            check=True,
            cwd=temporary,
        )
    print("Source headers and distributions verified")
