"""Unit tests for the consumption charm (ops Scenario Context)."""

from unittest.mock import Mock

import ops
import pytest
from ops.testing import Container, Context, State

VALID_ALLOWLIST = "canonical.com,ubuntu.com,snapcraft.io"


def _run_pebble_ready(ctx, container, config):
    return ctx.run(
        ctx.on.pebble_ready(container),
        State(containers=[container], config=config, leader=True),
    )


def test_valid_allowlist_replans_and_declares_port(charm_module, meta, charm_dir, monkeypatch):
    set_ports = Mock()
    monkeypatch.setattr(ops.Unit, "set_ports", set_ports)

    ctx = Context(charm_module.ConsumptionCharm, meta=meta, charm_root=charm_dir)
    container = Container("search-api", can_connect=True)
    out = _run_pebble_ready(ctx, container, {"search-origin-domains": VALID_ALLOWLIST})

    layer = out.get_container("search-api").layers["search-api"]
    service = layer.services["search-api"]
    assert service.command == charm_module.PEBBLE_COMMAND
    assert service.command.startswith("/bin/python3 -m uvicorn")
    assert "--port 8000" in service.command
    assert "/usr/bin/python3" not in service.command
    assert service.environment == {"APP_SEARCH_ORIGIN_DOMAINS": VALID_ALLOWLIST}
    assert service.working_dir == "/app"
    assert service.startup == "enabled"
    assert service.override == "replace"

    set_ports.assert_called_once_with(ops.Port("tcp", 8000))

    assert isinstance(out.unit_status, ops.MaintenanceStatus)
    assert "prototype" in out.unit_status.message


def test_empty_allowlist_is_valid_and_denies_all(charm_module, meta, charm_dir):
    ctx = Context(charm_module.ConsumptionCharm, meta=meta, charm_root=charm_dir)
    container = Container("search-api", can_connect=True)
    out = _run_pebble_ready(ctx, container, {"search-origin-domains": ""})

    service = out.get_container("search-api").layers["search-api"].services["search-api"]
    assert service.environment == {"APP_SEARCH_ORIGIN_DOMAINS": ""}
    assert isinstance(out.unit_status, ops.MaintenanceStatus)


def test_config_changed_declares_port_without_container(charm_module, meta, charm_dir, monkeypatch):
    set_ports = Mock()
    monkeypatch.setattr(ops.Unit, "set_ports", set_ports)

    ctx = Context(charm_module.ConsumptionCharm, meta=meta, charm_root=charm_dir)
    out = ctx.run(
        ctx.on.config_changed(),
        State(containers=[Container("search-api", can_connect=False)], leader=True),
    )
    set_ports.assert_called_once_with(ops.Port("tcp", 8000))
    assert isinstance(out.unit_status, ops.WaitingStatus)


@pytest.mark.parametrize(
    ("allowlist", "offending"),
    [
        ("canonical.com,https://ubuntu.com", "https://ubuntu.com"),
        ("canonical.com,ubuntu.com:443", "ubuntu.com:443"),
        ("canonical.com,ubuntu.com/snapcraft", "ubuntu.com/snapcraft"),
        ("canonical.com,*.ubuntu.com", "*.ubuntu.com"),
        ("canonical.com, ubuntu.com", " ubuntu.com"),
        ("canonical.com,,ubuntu.com", ""),
    ],
)
def test_invalid_allowlist_entry_blocks(
    charm_module, meta, charm_dir, allowlist, offending
):
    ctx = Context(charm_module.ConsumptionCharm, meta=meta, charm_root=charm_dir)
    container = Container("search-api", can_connect=True)
    out = _run_pebble_ready(ctx, container, {"search-origin-domains": allowlist})

    assert isinstance(out.unit_status, ops.BlockedStatus)
    assert "search-origin-domains" in out.unit_status.message
    assert repr(offending) in out.unit_status.message
    # the workload genuinely fails closed: the layer is replanned with an
    # empty, deny-all allowlist instead of keeping the previous config
    service = out.get_container("search-api").layers["search-api"].services["search-api"]
    assert service.environment == {"APP_SEARCH_ORIGIN_DOMAINS": ""}


def test_invalid_config_fails_closed_and_recovers(charm_module, meta, charm_dir):
    ctx = Context(charm_module.ConsumptionCharm, meta=meta, charm_root=charm_dir)
    container = Container("search-api", can_connect=True)
    valid = {"search-origin-domains": "canonical.com,ubuntu.com"}

    # start with a valid allowlist: the workload runs with it
    out = ctx.run(
        ctx.on.pebble_ready(container),
        State(containers=[container], config=valid, leader=True),
    )
    running = out.get_container("search-api")
    service = running.layers["search-api"].services["search-api"]
    assert service.environment == {"APP_SEARCH_ORIGIN_DOMAINS": "canonical.com,ubuntu.com"}
    assert isinstance(out.unit_status, ops.MaintenanceStatus)

    # valid -> invalid: blocked, and the workload is switched to deny-all
    out2 = ctx.run(
        ctx.on.config_changed(),
        State(
            containers=[running],
            config={"search-origin-domains": "canonical.com,https://ubuntu.com"},
            leader=True,
        ),
    )
    assert isinstance(out2.unit_status, ops.BlockedStatus)
    assert "https://ubuntu.com" in out2.unit_status.message
    service2 = out2.get_container("search-api").layers["search-api"].services["search-api"]
    assert service2.environment == {"APP_SEARCH_ORIGIN_DOMAINS": ""}

    # recovery: fixing the config restores the allowlist and the
    # maintenance status
    out3 = ctx.run(
        ctx.on.config_changed(),
        State(containers=[out2.get_container("search-api")], config=valid, leader=True),
    )
    assert isinstance(out3.unit_status, ops.MaintenanceStatus)
    service3 = out3.get_container("search-api").layers["search-api"].services["search-api"]
    assert service3.environment == {"APP_SEARCH_ORIGIN_DOMAINS": "canonical.com,ubuntu.com"}
