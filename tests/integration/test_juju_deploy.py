"""Integration test placeholder for the prototype deployment recipe.

This module never executes: juju, charmcraft, rockcraft and docker are
unavailable in the authoring container, and the recipe in
docs/deploy-prototype-locally.md is documented-only and unvalidated. It is
unconditionally skipped so that it is always collected and reported as
skipped, never mistaken for deployment evidence.
"""

import pytest

pytest.skip(
    "prototype placeholder: deployment recipe in docs/deploy-prototype-locally.md "
    "is unvalidated",
    allow_module_level=True,
)

# Test plan to implement on a Juju-enabled machine (none of it is runnable
# here; the steps below mirror the documented-only recipe):
#
# 1. `rockcraft pack` in charms/consumption/ and charms/publication/, push
#    both rocks to a registry reachable from the cluster;
# 2. `charmcraft pack` in both charm directories;
# 3. `juju add-model`, then deploy each charm with
#    `--resource search-api-image=<ref>` / `--resource publication-image=<ref>`;
# 4. assert `juju status` reports the prototype MaintenanceStatus messages;
# 5. `kubectl -n <model> port-forward svc/consumption 8000:8000` (fallback:
#    `kubectl -n <model> port-forward pod/consumption-0 8000:8000`) and
#    assert GET /healthz returns 200 and GET /v1/search returns 501 for an
#    allowed origin; likewise `svc/publication 8001:8001` with GET
#    /healthz 200 and /v1/publication/* 501;
# 6. assert `juju run` remove/restore fail with the not-implemented message
#    and change no state.
