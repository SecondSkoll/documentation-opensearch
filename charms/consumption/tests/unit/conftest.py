"""Shared fixtures for the consumption charm unit tests.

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


consumption_charm = _load_module(CHARM_DIR / "src/charm.py", "consumption_charm")
consumption_search_app = _load_module(CHARM_DIR / "app/search_app.py", "consumption_search_app")


@pytest.fixture(scope="module")
def charm_module():
    return consumption_charm


@pytest.fixture(scope="module")
def app_module():
    return consumption_search_app


@pytest.fixture(scope="module")
def charm_dir():
    return CHARM_DIR


@pytest.fixture(scope="module")
def meta():
    """The full charmcraft.yaml dict; Context extracts config from it."""
    return yaml.safe_load(CHARMCRAFT_YAML.read_text())


@pytest.fixture
def allowlist(monkeypatch):
    """The example allowlist from docs/consumption.md:40."""
    domains = "canonical.com,ubuntu.com,snapcraft.io"
    monkeypatch.setenv("APP_SEARCH_ORIGIN_DOMAINS", domains)
    return domains
