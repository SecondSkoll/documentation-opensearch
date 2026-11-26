#!/usr/bin/env python3
"""Publication prototype charm.

Sidecar charm for the Publication service described in docs/publication.md.
The workload image is packed separately with rockcraft (see rockcraft.yaml in
this directory); this charm only starts it.

Prototype scope: every /v1/publication/* endpoint answers 501 and the
remove/restore Juju actions always fail without changing state, so this charm
declares the workload port with set_ports, replans the workload service and
reports a maintenance status disclosing the prototype state. No config
options, relations or secrets exist.
"""

import logging
import re

import ops

logger = logging.getLogger(__name__)

CONTAINER_NAME = "publication-api"
PEBBLE_COMMAND = "/bin/python3 -m uvicorn publication_app:app --host 0.0.0.0 --port 8001"

# <project>/<version>: the project slug shape is shared with the Consumption
# search API's `project` query parameter.
_PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _valid_target(target) -> bool:
    """Whether target is a well-formed <project>/<version> string."""
    if not isinstance(target, str) or target.count("/") != 1:
        return False
    project, version = target.split("/")
    return bool(_PROJECT_RE.fullmatch(project) and _VERSION_RE.fullmatch(version))


class PublicationCharm(ops.CharmBase):
    def __init__(self, *args):
        super().__init__(*args)
        self.container = self.unit.get_container(CONTAINER_NAME)
        self.framework.observe(self.on.publication_api_pebble_ready, self._on_pebble_ready)
        self.framework.observe(self.on.config_changed, self._on_config_changed)
        self.framework.observe(self.on.remove_action, self._on_remove_action)
        self.framework.observe(self.on.restore_action, self._on_restore_action)

    def _on_pebble_ready(self, event):
        self._replan(event)

    def _on_config_changed(self, event):
        self._replan(event)

    def _replan(self, event):
        # Declare the workload port on both events so the Juju-managed
        # Kubernetes Service exposes it for port-forwarding.
        self.unit.set_ports(ops.Port("tcp", 8001))

        if not self.container.can_connect():
            self.unit.status = ops.WaitingStatus(f"waiting for {CONTAINER_NAME} container")
            event.defer()
            return

        self.container.add_layer(CONTAINER_NAME, self._pebble_layer(), combine=True)
        self.container.replan()
        self.unit.status = ops.MaintenanceStatus(
            "prototype: publication API unimplemented; all endpoints 501, actions fail"
        )
        logger.info("replanned %s", CONTAINER_NAME)

    def _pebble_layer(self) -> ops.pebble.Layer:
        return ops.pebble.Layer(
            {
                "summary": "publication prototype workload layer",
                "description": "runs the prototype publication API service",
                "services": {
                    CONTAINER_NAME: {
                        "override": "replace",
                        "startup": "enabled",
                        "command": PEBBLE_COMMAND,
                        "working-dir": "/app",
                    }
                },
            }
        )

    def _on_remove_action(self, event):
        self._handle_target_action(event, "remove")

    def _on_restore_action(self, event):
        self._handle_target_action(event, "restore")

    def _handle_target_action(self, event: ops.ActionEvent, action_name: str):
        target = event.params.get("target")
        if not _valid_target(target):
            event.fail(
                f"invalid target {target!r}: expected <project>/<version>, with a lowercase "
                "project slug and a nonempty version slug"
            )
            return
        # Honest failure: the transition is not implemented and nothing changed.
        event.fail(f"{action_name} is not implemented in this prototype; no state was changed")


if __name__ == "__main__":
    ops.main(PublicationCharm)
