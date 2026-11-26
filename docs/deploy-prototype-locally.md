# How to deploy the search prototype locally with Juju

This guide shows you how to deploy the two prototype charms — `consumption`
and `publication` — on a Juju-managed Kubernetes cloud and verify their
behaviour from your workstation with `kubectl port-forward` and `curl`.

> **Documented only — not executed or validated in the authoring environment**
> (no juju/charmcraft/rockcraft/docker). Commands are the intended route, not
> a verified one. Nothing in this guide has been run end to end; expect to
> adapt details to your environment.

## Prerequisites

- A Juju-enabled machine bootstrapped on a Kubernetes cloud (for example
  microk8s with `uv run juju bootstrap`), with `kubectl` configured for the same
  cluster.
- `uv`, `charmcraft`, `rockcraft` and `curl` installed. The commands below use
  `uv run` to invoke the deployment tools; it does not install those tools.
- A container registry reachable from the cluster (for example the microk8s
  registry at `localhost:32000`).
- A checkout of this repository, with the repository root as your working
  directory. Run every command from the root unless a block changes
  directory; each block that `cd`s into a charm directory returns you to
  the root before it ends, so the next block starts from the root.

The prototype's Python tests need none of the deployment tools; use `uv`
with Python 3.12 or newer available:

```bash
uv sync
uv run pytest
```

These are unit and static packaging-contract checks, not pack/deploy tests.
The integration placeholder is unconditionally skipped.

## Pack the workload images

Pack each charm's rock and push it to your registry. Replace `<registry>`
with your registry address in the push and deploy commands before running
them:

```bash
cd charms/consumption
uv run rockcraft pack
uv run rockcraft.skopeo --insecure-policy copy \
    oci-archive:consumption_0.1.0_amd64.rock docker://<registry>/consumption:0.1.0

cd ../publication
uv run rockcraft pack
uv run rockcraft.skopeo --insecure-policy copy \
    oci-archive:publication_0.1.0_amd64.rock docker://<registry>/publication:0.1.0

# back to the repository root
cd ../..
```

`uv run rockcraft pack` writes each rock as `<name>_<version>_<platform>.rock` —
for example `consumption_0.1.0_amd64.rock`. `--insecure-policy` is the flag
the Rockcraft publish documentation uses with skopeo, which otherwise
expects a containers policy file on the host.

The `docker://` push verifies the registry's TLS certificate by default: use
a registry reachable over HTTPS. If your registry is the plain-HTTP
development registry on the machine's loopback (the microk8s
`localhost:32000` example), skopeo refuses the push until you explicitly
disable destination TLS verification for that one push — an insecure,
loopback-only development choice, never a default and never for a registry
reached over the network:

```bash
uv run rockcraft.skopeo --insecure-policy copy --dest-tls-verify=false \
    oci-archive:charms/consumption/consumption_0.1.0_amd64.rock docker://localhost:32000/consumption:0.1.0
```

## Pack the charms

```bash
cd charms/consumption
uv run charmcraft pack

cd ../publication
uv run charmcraft pack

# back to the repository root
cd ../..
```

This produces `consumption_amd64.charm` and `publication_amd64.charm` in the
respective charm directories.

## Deploy

```bash
uv run juju add-model docs-search-prototype

uv run juju deploy ./charms/consumption/consumption_amd64.charm consumption \
    --resource search-api-image=<registry>/consumption:0.1.0 \
    --config search-origin-domains="canonical.com,ubuntu.com,snapcraft.io"

uv run juju deploy ./charms/publication/publication_amd64.charm publication \
    --resource publication-image=<registry>/publication:0.1.0

uv run juju status
```

Both units should reach a **maintenance** status disclosing the prototype
state, with messages like:

- consumption: `prototype: search unimplemented; /v1/search returns 501`
- publication: `prototype: publication API unimplemented; all endpoints 501, actions fail`

If a unit reports **blocked**, its `search-origin-domains` config contains an
invalid entry (the status names it). While the unit is blocked the workload
enforces an empty, deny-all allowlist; fix the config and the charm replans
with the corrected list.

## Verify over port-forward

Forward the consumption workload port:

```bash
uv run kubectl -n docs-search-prototype port-forward svc/consumption 8000:8000
```

In another shell:

```bash
uv run curl http://localhost:8000/healthz
uv run curl http://localhost:8000/openapi.json
uv run curl -i "http://localhost:8000/v1/search?q=install&project=docs&version=2.1" \
    -H "Origin: https://docs.ubuntu.com"
```

Then forward the publication workload port:

```bash
uv run kubectl -n docs-search-prototype port-forward svc/publication 8001:8001
```

In another shell:

```bash
uv run curl http://localhost:8001/healthz
uv run curl -i -X POST http://localhost:8001/v1/publication/token/exchange
```

Each charm declares its workload port (8000 for consumption, 8001 for
publication), which is intended to expose it on Juju's managed Service;
this has not been verified on a live deployment. If the Service forward
fails — for example on a Juju version that does not patch the application
Service from opened ports — use
the pod directly; this fallback is independent of Service port
configuration. Run each forward in its own shell:

```bash
uv run kubectl -n docs-search-prototype port-forward pod/consumption-0 8000:8000
uv run kubectl -n docs-search-prototype port-forward pod/publication-0 8001:8001
```

## Expected prototype behaviour

These are the intended, honest prototype responses:

For the complete current parameters, responses and OpenAPI specifications,
see the [Consumption API reference](consumption-api.md) and
[Publication API reference](publication-api.md).

| Request | Response |
|---|---|
| `GET /healthz` (either service) | `200 {"status": "ok"}` |
| `GET /openapi.json` (either service) | `200`, the OpenAPI 3.1 JSON document of that service's current API |
| `GET /v1/search` with an allowed origin and valid `q`, `project` and `version` | `501`, search execution or wider scopes not implemented |
| `GET /v1/search` with an allowed origin but missing or invalid `q`, `project` or `version` | `422`, invalid search parameters |
| `OPTIONS /v1/search` with an allowed origin | `204`, echoes only that origin; allows `GET, OPTIONS` and `content-type`; includes `Vary: Origin` |
| `GET /v1/search` or `OPTIONS /v1/search` with a missing, `null`, duplicated, malformed, HTTP, non-default-port or unlisted origin | `403`, with `Vary: Origin` and no `Access-Control-Allow-*` headers |
| Any of the six declared publication operations under `/v1/publication/` | `501`, naming the `docs/publication.md` section for the real behaviour |
| `uv run juju run publication/0 remove target=docs/2.1` | action fails: `remove is not implemented in this prototype; no state was changed` |

```bash
uv run juju run publication/0 remove target=docs/2.1
uv run juju run publication/0 restore target=docs/2.1
```

Both actions must fail as shown; they never change state and never report a
deadline in this prototype.

## Completion test

The deployment is verifiable when, through the port-forwards:

1. both `/healthz` endpoints return `200 {"status": "ok"}`, and
2. `uv run juju status` shows both prototype maintenance messages.

## Not covered by this prototype

- **Ingress and public routed paths are future work.** Routing through
  `ingress-configurator` with the hostname and paths from
  [docs/deployment.md](deployment.md) is deliberately not implemented or
  verified here; nothing in this guide proves PS7 routability. Verification
  is by `kubectl port-forward` only.
- **Doc discrepancy, recorded — file unedited:** line 6 of
  `docs/deployment.md` describes the publication API paths as `/v1/` plus
  `publish/`, while the ingress command on line 16 configures
  `paths=/v1/publication/`. This prototype serves `/v1/publication/`,
  matching the operational command on line 16. Reconcile the document
  separately.
- **No backends:** the prototype never contacts OpenSearch or PostgreSQL;
  there are no backend relations or credentials to configure.
