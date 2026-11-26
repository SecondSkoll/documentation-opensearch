"""Unit tests for the publication charm (ops Scenario Context).

Verifies truthful failure modes: malformed targets fail with the expected
format, well-formed targets fail with a not-implemented message and set no
results; the workload port is declared via set_ports; the unit reports the
prototype maintenance status.
"""

from unittest.mock import Mock

import ops
import pytest
from ops.testing import ActionFailed, Container, Context, State


@pytest.mark.parametrize(
    "target",
    [
        "docs/2.1",
        "kafka-operator/3.0-beta1",
    ],
)
@pytest.mark.parametrize("action", ["remove", "restore"])
def test_well_formed_target_fails_not_implemented(
    charm_module, meta, action, target
):
    ctx = Context(charm_module.PublicationCharm, meta=meta)
    with pytest.raises(ActionFailed) as exc_info:
        ctx.run(ctx.on.action(action, params={"target": target}), State())

    message = exc_info.value.message
    assert action in message
    assert "not implemented in this prototype" in message
    assert "no state was changed" in message
    # no results were fabricated
    assert not ctx.action_results
    assert not ctx.action_logs


@pytest.mark.parametrize(
    "target",
    [
        "docs",  # no version
        "docs/2.1/extra",  # extra path segment
        "/2.1",  # empty project
        "docs/",  # empty version
        "Bad_Project/2.1",  # project slug shape
        "docs/../../etc",  # invalid version slug
        "not a target",
        "",
    ],
)
@pytest.mark.parametrize("action", ["remove", "restore"])
def test_malformed_target_fails_with_format_message(
    charm_module, meta, action, target
):
    ctx = Context(charm_module.PublicationCharm, meta=meta)
    with pytest.raises(ActionFailed) as exc_info:
        ctx.run(ctx.on.action(action, params={"target": target}), State())

    message = exc_info.value.message
    assert "invalid target" in message
    assert "<project>/<version>" in message
    assert "not implemented" not in message
    assert not ctx.action_results


def test_missing_target_fails_with_format_message(charm_module, meta):
    ctx = Context(charm_module.PublicationCharm, meta=meta)
    with pytest.raises(ActionFailed) as exc_info:
        ctx.run(ctx.on.action("remove", params={}), State())
    assert "<project>/<version>" in exc_info.value.message


def test_pebble_ready_replans_and_declares_port(charm_module, meta, charm_dir, monkeypatch):
    set_ports = Mock()
    monkeypatch.setattr(ops.Unit, "set_ports", set_ports)

    ctx = Context(charm_module.PublicationCharm, meta=meta, charm_root=charm_dir)
    container = Container("publication-api", can_connect=True)
    out = ctx.run(
        ctx.on.pebble_ready(container),
        State(containers=[container], leader=True),
    )

    layer = out.get_container("publication-api").layers["publication-api"]
    service = layer.services["publication-api"]
    assert service.command == charm_module.PEBBLE_COMMAND
    assert service.command.startswith("/bin/python3 -m uvicorn")
    assert "--port 8001" in service.command
    assert "/usr/bin/python3" not in service.command
    assert service.environment == {}
    assert service.working_dir == "/app"
    assert service.startup == "enabled"
    assert service.override == "replace"

    set_ports.assert_called_once_with(ops.Port("tcp", 8001))

    assert isinstance(out.unit_status, ops.MaintenanceStatus)
    assert "prototype" in out.unit_status.message
    assert "actions fail" in out.unit_status.message
