# Publication API (prototype)

Reference for the current HTTP surface of the Publication workload
(`charms/publication/app/publication_app.py`, served by uvicorn inside the
publication rock on port 8001): paths, responses, request-body contract and
the implementation status of each operation. Planned semantics from the
design docs appear separately, under
[Planned contract (not implemented)](#planned-contract-not-implemented), and
are **not** what the API does today.

> **Prototype status.** `GET /healthz` is live; **all six `/v1/publication/*`
> operations return `501`** with a body naming the `docs/publication.md`
> section that specifies the real behaviour. **No authentication is
> enforced.** The workload serves its current-behavior OpenAPI 3.1
> specification at `GET /openapi.json` (the interactive docs UIs `/docs` and
> `/redoc` stay disabled). The committed export is
> [`docs/api/publication.openapi.json`](api/publication.openapi.json),
> Regenerate it from the repository root with
> `uv run python tools/export_openapi.py` after `uv sync` (Python 3.12 or newer).

## Base URLs

- **Prototype:** `http://localhost:8001`, reached through
  `kubectl port-forward` — see
  [How to deploy the search prototype locally with Juju](deploy-prototype-locally.md).
  This is the only base that exists today.
- **Planned public base:** `https://search.canonical.com/v1/publication/`,
  per the ingress command in [Deployment](deployment.md).
  **Planned, not implemented**: no ingress or public routing exists in the
  prototype. The same page also describes the publication paths as
  `/v1/publish/`; that wording discrepancy is recorded — file unedited — in
  [How to deploy the search prototype locally with Juju](deploy-prototype-locally.md).
  The implemented prefix is `/v1/publication/`.

## Authentication

- **Current:** none enforced. The served OpenAPI specification declares no
  security scheme, and the token exchange itself is a `501` stub — nothing
  authenticates anything today.
- **Planned:** a project authenticates with its bootstrap secret at the
  exchange endpoint and receives a ten-minute Publication-only token bound
  to the project, version, build and manifest digest; every operation checks
  expiry, scope and the project's current grant
  ([Publication design](publication.md), "RTD upload token exchange").

## Resource model and REST notes

The API's single resource is a **release**: one staged snapshot of a project
version, driven through begin, batch upload, seal, activation and
inspection. The prototype paths use action-style subpaths (`/batches`,
`/seal`, `/activate`) under the resource rather than a strictly REST-pure
verb mapping; this is pragmatic REST, retained deliberately. A REST-pure
alternative for Begin — `POST /v1/publication/releases` — is an **open
design decision**; the path is unchanged in this task.

`{release_id}` is an unconstrained string segment today: the design defines
no ID format, and the prototype accepts any segment (so no `422` for a
malformed ID can ever occur; the served specification declares none).

## Endpoints

### `POST /v1/publication/token/exchange`

- **Current response:** `501`
  `{"detail": "token exchange is not implemented in this prototype; see docs/publication.md, RTD upload token exchange (lines 7-9)"}`.
- **Request body:** no request body is required or defined; the prototype
  stub does not read or validate a supplied body — a request with a body is
  not rejected and receives the same `501`.
- **Planned:** exchange the project's bootstrap secret for the ten-minute
  release-scoped token described under
  [Authentication](#authentication); the token permits only Begin/resume,
  declared-batch upload, seal/verify and status for that release.
- **Status: stub — 501.**

### `POST /v1/publication/releases/begin`

- **Current response:** `501`
  `{"detail": "Begin is not implemented in this prototype; see docs/publication.md, operation table (lines 19-25)"}`.
- **Request body:** no request body is required or defined; the prototype
  stub does not read or validate a supplied body — a request with a body is
  not rejected and receives the same `501`.
- **Planned:** validate manifest and quotas and reserve one release; a
  replay with the same release ID and digest returns the existing status, a
  conflicting digest is rejected
  ([Publication design](publication.md), operation table).
- **Status: stub — 501.**

### `POST /v1/publication/releases/{release_id}/batches`

- **Current response:** `501`
  `{"detail": "Upload batch is not implemented in this prototype; see docs/publication.md, operation table (lines 19-25)"}`.
- **Request body:** no request body is required or defined; the prototype
  stub does not read or validate a supplied body — a request with a body is
  not rejected and receives the same `501`.
- **Planned:** accept only declared batch IDs and digests, validate schema,
  canonical URLs, size and chunk uniqueness, and upsert by deterministic ID
  (identical bytes may be retried)
  ([Publication design](publication.md), operation table).
- `{release_id}`: unconstrained string segment today.
- **Status: stub — 501.**

### `POST /v1/publication/releases/{release_id}/seal`

- **Current response:** `501`
  `{"detail": "Seal and verify is not implemented in this prototype; see docs/publication.md, operation table (lines 19-25)"}`.
- **Request body:** no request body is required or defined; the prototype
  stub does not read or validate a supplied body — a request with a body is
  not rejected and receives the same `501`.
- **Planned:** close admission, drain in-flight writes, check complete
  receipts and the searchable count; a sealed release never reopens
  ([Publication design](publication.md), operation table).
- `{release_id}`: unconstrained string segment today.
- **Status: stub — 501.**

### `POST /v1/publication/releases/{release_id}/activate`

- **Current response:** `501`
  `{"detail": "Activate is not implemented in this prototype; see docs/publication.md, operation table (lines 19-25)"}`.
- **Request body:** no request body is required or defined; the prototype
  stub does not read or validate a supplied body — a request with a body is
  not rejected and receives the same `501`.
- **Planned:** require a verified release, a matching host confirmation and
  the expected version generation; a stale event conflicts and an exact
  replay returns the recorded outcome
  ([Publication design](publication.md), operation table). **Activation is
  never reachable with the upload/publication token alone** — it needs the
  separately granted host confirmation (see below).
- `{release_id}`: unconstrained string segment today.
- **Status: stub — 501.**

### `GET /v1/publication/releases/{release_id}`

- **Current response:** `501`
  `{"detail": "Inspect is not implemented in this prototype; see docs/publication.md, operation table (lines 19-25)"}`.
- **Request body:** no request body is required or defined; the prototype
  stub does not read or validate a supplied body — a request with a body is
  not rejected and receives the same `501`.
- **Planned:** distinguish queued for deletion, deletion cancelled and
  awaiting publication, active, and purged; cancelling deletion does not set
  an active release pointer
  ([Publication design](publication.md), operation table).
- `{release_id}`: unconstrained string segment today.
- **Status: stub — 501.**

### `GET /healthz`

Liveness endpoint, used by the deployment recipe's completion test.

| Status | Body | Status today |
|---|---|---|
| `200` | `{"status": "ok"}` | implemented |

## Planned contract (not implemented)

Everything in this section is **design intent only**, from the
[Publication design](publication.md). None of it is enforced or implemented
by the prototype, and none of it appears in the served specification. No
planned request or response wire format for any operation is specified yet,
so none is invented here. A machine-readable planned OpenAPI contract is
deferred until the token exchange, manifest and batch wire formats receive
design sign-off; the current specification describes only prototype behavior.

- **Per-operation semantics and idempotency:** Begin replay returns the
  existing status for the same ID and digest; batches upsert by
  deterministic ID and identical bytes may be retried; activation replays
  return the recorded outcome and stale events conflict (the operation
  table in the [Publication design](publication.md)).
- **Host confirmation (proposed operation):**
  `POST /v1/publication/releases/{release_id}/host-confirmation` —
  **proposed; needs design sign-off; not implemented.** No such route exists
  in the prototype or in the served specification. The design requires the
  trusted runner to confirm that RTD is serving the verified build
  ("RTD hosting confirmation" in the [Publication design](publication.md)).
  **Grant boundary:** only the separately granted trusted runner identity
  holds the host-confirmation grant — the closing rule of that same
  section — and the RTD upload/publication token can **never** confirm a
  host or activate a release; it permits only Begin/resume,
  declared-batch upload, seal/verify and status for its release
  ("RTD upload token exchange" in the [Publication design](publication.md)).

## Operator-only actions

`remove <project>/<version>` and `restore <project>/<version>` are **Juju
actions on the deployed publisher charm, not HTTP endpoints**
([Publication design](publication.md), "Operator-only version cleanup").
Browser, upload and host-confirmation identities cannot invoke them. In the
prototype both actions fail without changing state; the
[deployment recipe](deploy-prototype-locally.md) shows the expected action
failures in its behaviour table.

## See also

- [Publication design](publication.md) — the normative description of the
  intended behaviour.
- [Keeping documentation search safe](security-and-decisions.md) — the
  safeguard model behind the grant boundaries.
- [`docs/api/publication.openapi.json`](api/publication.openapi.json) — the
  committed OpenAPI 3.1 export (`uv run python tools/export_openapi.py`).
