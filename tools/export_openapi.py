"""Deterministic OpenAPI 3.1 export for the two prototype workloads.

Loads charms/consumption/app/search_app.py and
charms/publication/app/publication_app.py by file path under unique module
names (the same by-path loader pattern as the charms' tests/unit/conftest.py
files, so nothing depends on an installed package), calls each FastAPI app's
openapi() and writes the documents to docs/api/:

    uv run python tools/export_openapi.py

The serialization is canonical (json.dumps with indent=2 and sort_keys=True,
plus a trailing newline), so repeated runs are byte-identical;
tests/static/test_openapi_exports.py fails if the committed files drift.
"""

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Artifact name -> the workload module whose app.openapi() is exported.
APPS = {
    "consumption": "charms/consumption/app/search_app.py",
    "publication": "charms/publication/app/publication_app.py",
}


def _load_module(path: Path, name: str):
    module_spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


def generate() -> dict[str, dict]:
    """The current OpenAPI document of each workload: artifact name -> schema."""
    return {
        name: _load_module(REPO / path, f"export_{name}_app").app.openapi()
        for name, path in APPS.items()
    }


def main() -> int:
    out_dir = REPO / "docs" / "api"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, schema in generate().items():
        target = out_dir / f"{name}.openapi.json"
        target.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n")
        print(f"wrote {target.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
