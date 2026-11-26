"""Shared fixtures for the publication charm unit tests.

Loads the charm and workload modules by file path under unique module names so
the tests never depend on an installed package or on importable charm source
trees.
"""

import importlib.util
from pathlib import Path

import pytest
import yaml

CHARM_DIR = Path(__file__).resolve().parents[2]
CHARMCRAFT_YAML = CHARM_DIR / "charmcraft.yaml"


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


publication_charm = _load_module(CHARM_DIR / "src/charm.py", "publication_charm")
publication_publication_app = _load_module(
    CHARM_DIR / "app/publication_app.py", "publication_publication_app"
)


@pytest.fixture(scope="module")
def charm_module():
    return publication_charm


@pytest.fixture(scope="module")
def app_module():
    return publication_publication_app


@pytest.fixture(scope="module")
def charm_dir():
    return CHARM_DIR


@pytest.fixture(scope="module")
def meta():
    """The full charmcraft.yaml dict; Context extracts actions from it."""
    return yaml.safe_load(CHARMCRAFT_YAML.read_text())


@pytest.fixture
def client(app_module):
    from fastapi.testclient import TestClient

    return TestClient(app_module.app)
