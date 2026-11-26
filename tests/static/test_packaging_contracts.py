"""Structural packaging contracts for the prototype charms.

These are structural minima only. Pack, deploy and image-build checks were NOT
run: juju, charmcraft, rockcraft and docker are unavailable in the authoring
container, so nothing here proves the charms pack or deploy. What these
checks do pin down are the contracts the unit tests and the documented-only
deployment recipe rely on: the two charmcraft.yaml files are complete
metadata v2 documents, the charm/rock dependency files are separated, each
rock uses the virtualenv interpreter at /bin/python3 (never
/usr/bin/python3) with the python3-venv stage package and the explicit
requirements-app.txt, the rock service command byte-matches the Pebble
command in the charm, container/resource/service/module/port agree, the
publication route prefix is consistent, the recipe's port-forward targets are
backed by the declared ports, and the GitHub workflows stay inert.

Only the standard library and PyYAML are used, so this file always runs.
"""

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
CHARMS_DIR = REPO / "charms"
RECIPE = REPO / "docs" / "deploy-prototype-locally.md"
# Each workflow must echo-describe exactly these future steps and stay
# manually triggered, secret-free and otherwise inert.
WORKFLOWS = {
    "test.yaml": ("uv sync", "ruff check", "pytest"),
    "build.yaml": ("rockcraft pack", "push", "charmcraft pack"),
    "publish.yaml": ("Charmhub", "charmcraft upload"),
}

CHARMS = {
    "consumption": {
        "container": "search-api",
        "resource": "search-api-image",
        "module": "search_app",
        "port": 8000,
    },
    "publication": {
        "container": "publication-api",
        "resource": "publication-image",
        "module": "publication_app",
        "port": 8001,
    },
}


def _charm_dir(name):
    return CHARMS_DIR / name


def _charmcraft(name):
    return yaml.safe_load((_charm_dir(name) / "charmcraft.yaml").read_text())


def _rockcraft(name):
    return yaml.safe_load((_charm_dir(name) / "rockcraft.yaml").read_text())


def _charm_source(name):
    return (_charm_dir(name) / "src" / "charm.py").read_text()


def _requirements(path):
    entries = set()
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            entries.add(line)
    return entries


def test_charmcraft_metadata_is_complete():
    for name in CHARMS:
        data = _charmcraft(name)
        assert data["name"] == name
        assert data["summary"]
        assert data["description"]
        assert data["type"] == "charm"
        assert data["base"] == "ubuntu@24.04"
        assert "amd64" in data["platforms"]
        assert data["parts"]["charm"]["plugin"] == "charm"


def test_container_and_resource_pairing():
    for name, spec in CHARMS.items():
        data = _charmcraft(name)
        containers = data["containers"]
        assert list(containers) == [spec["container"]]
        assert containers[spec["container"]]["resource"] == spec["resource"]
        resources = data["resources"]
        assert list(resources) == [spec["resource"]]
        assert resources[spec["resource"]]["type"] == "oci-image"


def test_no_relations_or_extra_config():
    for name in CHARMS:
        data = _charmcraft(name)
        for role in ("requires", "provides", "peers"):
            assert role not in data, f"{name} must not declare {role} relations"
    assert list(_charmcraft("consumption")["config"]["options"]) == ["search-origin-domains"]
    option = _charmcraft("consumption")["config"]["options"]["search-origin-domains"]
    assert option["type"] == "string"
    assert option["default"] == ""
    assert "config" not in _charmcraft("publication")


def test_publication_actions_declare_required_string_target():
    actions = _charmcraft("publication")["actions"]
    assert sorted(actions) == ["remove", "restore"]
    for action in ("remove", "restore"):
        assert actions[action]["description"]
        assert actions[action]["params"]["target"]["type"] == "string"
        assert "target" in actions[action]["required"]
        assert actions[action]["additionalProperties"] is False


def test_dependency_files_are_separated():
    for name in CHARMS:
        charm_reqs = _requirements(_charm_dir(name) / "requirements.txt")
        app_reqs = _requirements(_charm_dir(name) / "requirements-app.txt")
        assert "ops" in charm_reqs
        assert not charm_reqs & {"fastapi", "uvicorn"}
        assert {"fastapi", "uvicorn"} <= app_reqs
        assert not app_reqs & {"ops", "httpx", "psycopg"}


def test_rockcraft_deploys_the_venv_interpreter():
    for name in CHARMS:
        raw = (_charm_dir(name) / "rockcraft.yaml").read_text()
        assert raw.startswith("# UNVALIDATED"), f"{name} rockcraft must stay labeled unvalidated"
        data = _rockcraft(name)
        assert data["base"] == "ubuntu@24.04"
        assert data["version"] == "0.1.0"
        assert "amd64" in data["platforms"]
        assert data["run-user"] == "_daemon_"

        deps = data["parts"]["deps"]
        assert deps["plugin"] == "python"
        assert deps["source"] == "."
        assert deps["python-requirements"] == ["requirements-app.txt"]
        assert "python3-venv" in deps["stage-packages"]


def test_rockcraft_app_code_lands_under_app():
    for name, spec in CHARMS.items():
        data = _rockcraft(name)
        app_code = data["parts"]["app-code"]
        assert app_code["plugin"] == "dump"
        assert app_code["source"] == "app/"
        expected = {f"{spec['module']}.py": f"app/{spec['module']}.py"}
        assert app_code["organize"] == expected
        assert (_charm_dir(name) / "app" / f"{spec['module']}.py").is_file()


def test_rock_service_matches_charm_pebble_command():
    for name, spec in CHARMS.items():
        data = _rockcraft(name)
        services = data["services"]
        assert list(services) == [spec["container"]]
        service = services[spec["container"]]
        assert service["startup"] == "enabled"
        assert service["override"] == "replace"
        assert service["working-dir"] == "/app"
        command = service["command"]
        assert command.startswith("/bin/python3 -m uvicorn")
        assert "/usr/bin/python3" not in command
        assert f"{spec['module']}:app" in command
        assert command.endswith(f"--port {spec['port']}")

        # byte-match with the charm's Pebble command
        source = _charm_source(name)
        match = re.search(r'PEBBLE_COMMAND = "([^"]+)"', source)
        assert match is not None
        assert match.group(1) == command

        # the charm declares the same port through Juju
        assert f'set_ports(ops.Port("tcp", {spec["port"]}))' in source


def test_consumption_env_wiring_only_where_config_exists():
    consumption = _charm_source("consumption")
    assert "APP_SEARCH_ORIGIN_DOMAINS" in consumption
    assert "search-origin-domains" in consumption
    publication = _charm_source("publication")
    assert "APP_SEARCH_ORIGIN_DOMAINS" not in publication
    assert "search-origin-domains" not in publication


def test_no_command_references_usr_bin_python3():
    for name in CHARMS:
        for service in _rockcraft(name)["services"].values():
            assert "/usr/bin/python3" not in service["command"]
        match = re.search(r'PEBBLE_COMMAND = "([^"]+)"', _charm_source(name))
        assert match is not None
        assert "/usr/bin/python3" not in match.group(1)
    assert "/usr/bin/python3" not in RECIPE.read_text()


def test_recipe_rock_artifact_names_match_rockcraft_yaml():
    recipe = RECIPE.read_text()
    for name in CHARMS:
        data = _rockcraft(name)
        platforms = list(data["platforms"])
        assert platforms == ["amd64"]
        # rockcraft names the archive <name>_<version>_<platform>.rock
        rock = f"{data['name']}_{data['version']}_{platforms[0]}.rock"
        assert rock in recipe, f"recipe must reference the {rock} that rockcraft pack writes"
        # regression guard: the dotted variant of the name never exists
        assert f"{data['name']}_{data['version']}.{platforms[0]}.rock" not in recipe


def test_publication_route_prefix_is_consistent():
    app_source = (_charm_dir("publication") / "app" / "publication_app.py").read_text()
    recipe = RECIPE.read_text()
    assert "/v1/publication/" in app_source
    assert "/v1/publication/" in recipe
    assert "/v1/publish" not in app_source
    assert "/v1/publish" not in recipe
    search_source = (_charm_dir("consumption") / "app" / "search_app.py").read_text()
    assert "/v1/search" in search_source


def test_recipe_ports_match_declared_ports():
    recipe = RECIPE.read_text()
    assert "Documented only" in recipe
    assert "port-forward svc/consumption 8000:8000" in recipe
    assert "port-forward svc/publication 8001:8001" in recipe
    assert "port-forward pod/consumption-0 8000:8000" in recipe
    assert "port-forward pod/publication-0 8001:8001" in recipe


def test_workflows_are_manual_only_and_inert():
    for filename, described_steps in WORKFLOWS.items():
        raw = (REPO / ".github" / "workflows" / filename).read_text()
        assert "workflow_dispatch" in raw, f"{filename} must be manually triggered"
        for step in described_steps:
            assert step in raw, f"{filename} must describe the future {step!r} step"
        for forbidden in ("secrets.", "push:", "pull_request:", "schedule:"):
            assert forbidden not in raw, f"{filename} must not contain {forbidden}"
