# Consumption API (prototype)

Reference for the current HTTP surface of the Consumption workload
(`charms/consumption/app/search_app.py`, served by uvicorn inside the
consumption rock on port 8000): paths, parameters, responses, headers and
the implementation status of each. The intended contract from the design
docs appears separately, under
[Planned contract (not implemented)](#planned-contract-not-implemented), and
is **not** what the API does today.

> **Prototype status.** Origin enforcement and `GET /healthz` are implemented
> and unit-tested; **every validated `GET /v1/search` request returns `501`**,
> because search execution is not implemented. The workload serves its
> current-behavior OpenAPI 3.1 specification at `GET /openapi.json` (the
> interactive docs UIs `/docs` and `/redoc` stay disabled). The committed
> export is [`docs/api/consumption.openapi.json`](api/consumption.openapi.json),
> Regenerate it from the repository root with
> `uv run python tools/export_openapi.py` after `uv sync` (Python 3.12 or newer).

## Base URLs

- **Prototype:** `http://localhost:8000`, reached through
  `kubectl port-forward` — see
  [How to deploy the search prototype locally with Juju](deploy-prototype-locally.md).
  This is the only base that exists today.
- **Planned public base:** `https://search.canonical.com/v1/search`, per
  [Deployment](deployment.md). **Planned, not implemented**: no ingress or
  public routing exists in the prototype.

## Endpoints

### `GET /healthz`

Liveness endpoint, used by the deployment recipe's completion test.

| Status | Body | Status today |
|---|---|---|
| `200` | `{"status": "ok"}` | implemented |

### `OPTIONS /v1/search`

CORS preflight. The origin check is identical to the actual (GET) request's.

With an **allowed** origin:

| Status | Body | Headers |
|---|---|---|
| `204` | empty | `Access-Control-Allow-Origin: <the accepted origin>` (echo only, never `*`), `Access-Control-Allow-Methods: GET, OPTIONS`, `Access-Control-Allow-Headers: content-type`, `Vary: Origin` |

With a **missing, `null`, duplicated, malformed, HTTP, non-default-port or
unlisted** origin:

| Status | Body | Headers |
|---|---|---|
| `403` | `{"detail": "origin not allowed"}` | `Vary: Origin`; **no** `Access-Control-Allow-*` headers |

Status today: **implemented** (both branches).

### `GET /v1/search`

The single search operation. The origin check runs **before** parameter
validation: a request with a missing `Origin` is `403` even when it carries
no query parameters at all. Parameter validation happens in the handler
after the origin check; it is not FastAPI query validation.

#### Parameters

| Parameter | In | Required | Current rule |
|---|---|---|---|
| `q` | query | yes | 1–256 characters; must not contain `*`; must not start with `{` or `[` after leading whitespace (wildcard expressions and raw search DSL are never accepted) |
| `project` | query | yes | must match `^[a-z0-9][a-z0-9-]{0,63}$` |
| `version` | query | yes | must match `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$` |
| `Origin` | header | yes | a single HTTPS origin on the deployment allowlist (grammar below) |
| `scope` | query | no | **optional, unconstrained string.** Any supplied value — including an empty string or a malformed selector — is currently accepted; no selector validation exists today, and every validated request returns `501` regardless of `scope` |

The `scope` declaration in the served OpenAPI specification carries no
`enum` or `pattern`: nothing restricts it today. The selector grammar exists
only under
[Planned contract (not implemented)](#planned-contract-not-implemented).

#### Responses

| Status | Body | Headers |
|---|---|---|
| `403` | `{"detail": "origin not allowed"}` | `Vary: Origin`; no `Access-Control-Allow-*` headers |
| `422` | `{"detail": "invalid search parameters"}` | `Access-Control-Allow-Origin: <the accepted origin>`, `Vary: Origin` |
| `501` | `{"detail": "search execution not implemented in this prototype"}` when `scope` is absent, empty or `version`; `{"detail": "wider search scopes are not implemented in this prototype"}` for **any other** `scope` value | `Access-Control-Allow-Origin: <the accepted origin>`, `Vary: Origin` |

Status today: **stub — 501** for every validated request. Search execution is
not implemented; the application never contacts a backend and never returns
fake or empty results.

#### Origin grammar (enforced today)

A single `Origin` header (duplicated headers are rejected) matching `https://`
plus bare hostname labels with an optional explicit `:443`. The normalized
hostname must equal an allowlist entry or end with `.` plus that entry; an
empty allowlist permits none. The allowlist is read from the
`APP_SEARCH_ORIGIN_DOMAINS` environment variable, which the charm sets from
its `search-origin-domains` config (example: `canonical.com,ubuntu.com,snapcraft.io`).
This is the origin contract from the static-allowlist paragraph of the
[Consumption design](consumption.md).

## Planned contract (not implemented)

Everything in this section is **design intent only**, from the
[Consumption design](consumption.md). None of it is enforced or implemented
by the prototype, and none of it appears in the served specification.

- **Result fields:** ranked title, plain-text snippet, canonical URL,
  project and version, per the opening paragraph of the
  [Consumption design](consumption.md). The design requires a
  bounded page size, but the parameter names for paging are not specified in
  the design — to be decided, not invented here. No successful-search wire
  format exists yet, so none is shown or declared anywhere.
- **Scope selector semantics**, per the scope rules in the
  [Consumption design](consumption.md): omitted or
  `version` searches only the active release of the page's project and
  version; `project` searches all active versions of the calling project;
  bounded nonempty lists may combine `global`, `global:all`, `<project>`,
  `<project>:<version>` and `<project>:all`, resolved by the rules on that
  page (`<project>` defaults to `stable` if active, otherwise the highest
  active semantic version; `<project>:<version>` matches the exact registered
  slug; `all` is reserved after the colon). Unknown project IDs, unregistered
  explicit versions and malformed selectors are planned to be rejected —
  none of that exists today.
- **Empty results versus unavailability**, per the closing paragraph of
  the [Consumption design](consumption.md): a
  registered-but-inactive project/version pair returns an empty result set,
  while a backend failure (missing active index, catalog outage, timeout,
  shard failure) is reported as *unavailable*, never as zero hits.
- **Cost and concurrency caps** are planned in that same closing
  paragraph; none exist today.

## Security

- **No caller authentication exists.** The CORS origin allowlist is
  enforced, but it is explicitly **not caller authentication** — see
  [Keeping documentation search safe](security-and-decisions.md) and the
  "CORS is not caller authentication" note in the
  [Consumption design](consumption.md).
- Error bodies are deliberately generic single-`detail` strings; no backend
  diagnostics are exposed.
- The served OpenAPI specification declares no security schemes: nothing is
  enforced, so nothing is implied.

## See also

- [Consumption design](consumption.md) — the normative description of the
  intended behaviour.
- [How to deploy the search prototype locally with Juju](deploy-prototype-locally.md) —
  verifying this surface over port-forward.
- [`docs/api/consumption.openapi.json`](api/consumption.openapi.json) — the
  committed OpenAPI 3.1 export (`uv run python tools/export_openapi.py`).
