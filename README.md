# Search for externally hosted Sphinx documentation

**Design and initial prototype — not production-ready.** This repository specifies four independently maintained areas and includes prototype Consumption and Publication charms with stub APIs. The design describes the intended solution, not implemented production behaviour. No Sphinx extension or production release is included; packaging and deployment remain unvalidated. Project teams still host their own HTML. Only public documentation is in scope.

| Area | Owns | Does not own |
|---|---|---|
| [Sphinx](docs/sphinx.md) | Post-build chunks, authenticated delivery from CI, search page with scope configured in `conf.py` | Index credentials or release visibility |
| [Publication](docs/publication.md) | Authenticated ingestion, verification, activation and withdrawal; PostgreSQL catalog writes | Reader traffic or site deployment |
| [Consumption](docs/consumption.md) | Read-only search for approved origins, scope validation and result delivery | Ingestion, index administration or catalog writes |
| [OpenSearch](docs/opensearch.md) | Private search cluster, mappings, capacity, backups and upgrades | Project registration or deciding which release is live |

Start with the [engineering brief](ENGINEERING-BRIEF.md) for the visibility model. The [deployment guide](DEPLOYMENT.md) covers rollout and recovery. [Security and open decisions](docs/security-and-decisions.md) lists the controls and evidence required before production.

## Prototype

An initial prototype of the Consumption and Publication sides lives under [`charms/`](charms/): two sidecar charms with FastAPI workloads and unvalidated Rockcraft definitions. Validated `GET /v1/search` requests and the six declared publication operations return 501; the publisher's Juju actions fail without changing state. The Python-level unit and static packaging-contract tests run locally with `uv sync` and `uv run pytest`; they do not build images or deploy charms. The three GitHub workflows are manual, message-only placeholders: they do not test, build or publish. For the deployment recipe (documented only, not validated here), see [How to deploy the search prototype locally with Juju](docs/deploy-prototype-locally.md).

The API reference pages document both surfaces with their current status — [Consumption API](docs/consumption-api.md) and [Publication API](docs/publication-api.md). Each workload serves its current-behavior OpenAPI 3.1 specification at `GET /openapi.json` (interactive docs UIs stay disabled); committed exports live in [`docs/api/`](docs/api/), regenerated with `uv run python tools/export_openapi.py`.
