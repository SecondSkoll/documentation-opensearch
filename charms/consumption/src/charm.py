#!/usr/bin/env python3
"""Consumption prototype charm.

Sidecar charm for the shared search API described in docs/consumption.md.
The workload image is packed separately with rockcraft (see rockcraft.yaml in
this directory); this charm only starts and configures it.

Prototype scope: search execution is not implemented. The workload enforces
the search-origin allowlist contract (consumption.md:40) and serves /healthz,
and answers every validated /v1/search request with 501. This charm declares
the workload port with set_ports (so the Juju-managed Kubernetes Service
exposes it for port-forwarding), validates the allowlist config, and reports
a maintenance status disclosing the prototype state. No backend or ingress
integrations exist.
"""

import logging
import re

import ops

logger = logging.getLogger(__name__)

CONTAINER_NAME = "search-api"
PEBBLE_COMMAND = "/bin/python3 -m uvicorn search_app:app --host 0.0.0.0 --port 8000"

# A bare lowercase hostname: no scheme, port, path, wildcard or whitespace.
# Entries that do not match block the charm and switch the workload to an
# empty, deny-all allowlist (fail closed); the empty config value is valid
# and also means deny-all.
_ALLOWLIST_ENTRY_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$")


class ConsumptionCharm(ops.CharmBase):
    def __init__(self, *args):
        super().__init__(*args)
        self.container = self.unit.get_container(CONTAINER_NAME)
        self.framework.observe(self.on.search_api_pebble_ready, self._on_pebble_ready)
        self.framework.observe(self.on.config_changed, self._on_config_changed)

    def _on_pebble_ready(self, event):
        self._replan(event)

    def _on_config_changed(self, event):
        self._replan(event)

    def _invalid_allowlist_entry(self):
        """Return the first invalid allowlist entry, or None if all are valid."""
        raw = self.config.get("search-origin-domains", "") or ""
        if raw == "":
            return None
        for entry in raw.split(","):
            if not _ALLOWLIST_ENTRY_RE.fullmatch(entry):
                return entry
        return None

    def _replan(self, event):
        # Declare the workload port on both events so the Juju-managed
        # Kubernetes Service exposes it for port-forwarding.
        self.unit.set_ports(ops.Port("tcp", 8000))

        invalid_entry = self._invalid_allowlist_entry()
        if invalid_entry is not None:
            # Fail closed for the workload as well, not only the status:
            # replan with an empty allowlist so the previously configured
            # origins stop being accepted until the config is fixed.
            if self.container.can_connect():
                self.container.add_layer(
                    CONTAINER_NAME, self._pebble_layer(""), combine=True
                )
                self.container.replan()
            self.unit.status = ops.BlockedStatus(
                f"invalid search-origin-domains entry: {invalid_entry!r}; expected a bare "
                "lowercase hostname (no scheme, port, path, wildcard or whitespace)"
            )
            return

        if not self.container.can_connect():
            self.unit.status = ops.WaitingStatus(f"waiting for {CONTAINER_NAME} container")
            event.defer()
            return

        origin_domains = self.config.get("search-origin-domains", "") or ""
        self.container.add_layer(CONTAINER_NAME, self._pebble_layer(origin_domains), combine=True)
        self.container.replan()
        self.unit.status = ops.MaintenanceStatus(
            "prototype: search unimplemented; /v1/search returns 501"
        )
        logger.info("replanned %s", CONTAINER_NAME)

    def _pebble_layer(self, origin_domains: str) -> ops.pebble.Layer:
        return ops.pebble.Layer(
            {
                "summary": "consumption prototype workload layer",
                "description": "runs the prototype search API service",
                "services": {
                    CONTAINER_NAME: {
                        "override": "replace",
                        "startup": "enabled",
                        "command": PEBBLE_COMMAND,
                        "working-dir": "/app",
                        "environment": {
                            "APP_SEARCH_ORIGIN_DOMAINS": origin_domains,
                        },
                    }
                },
            }
        )


if __name__ == "__main__":
    ops.main(ConsumptionCharm)
