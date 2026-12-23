# SPDX-License-Identifier: Apache-2.0
"""Check license headers and reject leaked caches, local state and junk in archives."""

import sys
import tarfile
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
    print("Source headers and distributions verified")
