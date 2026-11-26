# Search for externally hosted Sphinx documentation

**Design only.** This repository specifies four independently maintained areas. It contains no service, Sphinx extension, infrastructure manifests, or deployable release. Project teams still host their own HTML. Only public documentation is in scope.

| Area | Owns | Does not own |
|---|---|---|
| [Sphinx](docs/sphinx.md) | Post-build chunks, authenticated delivery from CI, search page with scope configured in `conf.py` | Index credentials or release visibility |
| [Publication](docs/publication.md) | Authenticated ingestion, verification, activation and withdrawal; PostgreSQL catalog writes | Reader traffic or site deployment |
| [Consumption](docs/consumption.md) | Read-only search for approved origins, scope validation and result delivery | Ingestion, index administration or catalog writes |
| [OpenSearch](docs/opensearch.md) | Private search cluster, mappings, capacity, backups and upgrades | Project registration or deciding which release is live |

Start with the [engineering brief](ENGINEERING-BRIEF.md) for the visibility model. The [deployment guide](DEPLOYMENT.md) covers rollout and recovery. [Security and open decisions](docs/security-and-decisions.md) lists the controls and evidence required before production.