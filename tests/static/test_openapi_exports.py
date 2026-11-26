"""Reproducibility and validity contract for the committed OpenAPI exports.

Imports tools/export_openapi.py by file path (the same by-path loader
pattern the charm unit tests use), regenerates both documents in-process and
asserts the committed docs/api/*.openapi.json files byte-match the tool's
canonical serialization. Any workload change without re-running
`uv run python tools/export_openapi.py` fails here. Only the standard
library is used, matching test_packaging_contracts.py style.
"""

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXPORTS_DIR = REPO / "docs" / "api"
EXPORTED = ("consumption", "publication")


def _load_tool():
    module_spec = importlib.util.spec_from_file_location(
        "export_openapi_tool", REPO / "tools" / "export_openapi.py"
    )
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def _canonical(document):
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def test_committed_exports_byte_match_the_regeneration():
    tool = _load_tool()
    generated = tool.generate()
    assert sorted(generated) == sorted(EXPORTED)
    for name in EXPORTED:
        committed = (EXPORTS_DIR / f"{name}.openapi.json").read_text()
        assert committed == _canonical(generated[name]), (
            f"{name} export is stale: run `uv run python tools/export_openapi.py`"
        )


def test_committed_exports_are_openapi_31_documents_with_paths():
    for name in EXPORTED:
        document = json.loads((EXPORTS_DIR / f"{name}.openapi.json").read_text())
        assert document["openapi"] == "3.1.0"
        assert document["paths"]
