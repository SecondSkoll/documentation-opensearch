"""Publication API workload (prototype).

FastAPI application served by uvicorn inside the publication rock
(charms/publication/rockcraft.yaml). Every /v1/publication/* route is an
explicit 501 stub whose body names the section of docs/publication.md that
specifies the real behaviour:

- token exchange: docs/publication.md "RTD upload token exchange" (lines 7-9);
- Begin, Upload batch, Seal and verify, Activate and Inspect: the operation
  table in docs/publication.md (lines 19-25).

Operator-only cleanup is deliberately absent from this API: per
docs/publication.md (line 29), the remove/restore transitions are exposed as
Juju actions on the deployed publisher charm, not HTTP endpoints.

/healthz is the only implemented route (liveness for the deployment recipe's
completion test).

The application serves its current-behavior OpenAPI 3.1 specification at
/openapi.json; the interactive docs UIs (/docs and /redoc) remain disabled.
"""

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

# The prototype exposes no interactive docs UI; it serves its OpenAPI
# specification at /openapi.json.
app = FastAPI(
    title="Documentation search — Publication API (prototype)",
    version="0.1.0",
    description=(
        "Prototype publication API. /healthz is live; all six /v1/publication/* "
        "operations are 501 stubs naming the docs/publication.md section that "
        "specifies the real behaviour, and operator-only cleanup (remove/restore) "
        "is exposed as Juju actions on the deployed publisher charm, not HTTP."
    ),
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json",
)

# Every JSON error body this app returns is exactly a single-key object
# {"detail": <string>}, so the documented error schemas are exact: `detail`
# required, no additional properties.
_ERROR_SCHEMA = {
    "type": "object",
    "properties": {"detail": {"type": "string"}},
    "required": ["detail"],
    "additionalProperties": False,
}

_TOKEN_EXCHANGE_SECTION = "see docs/publication.md, RTD upload token exchange (lines 7-9)"
_OPERATIONS_SECTION = "see docs/publication.md, operation table (lines 19-25)"

# Operator-only cleanup (remove/restore) is a Juju action on the deployed
# publisher charm, not an HTTP endpoint: docs/publication.md, line 29.
_ACTIONS_NOTE = (
    "operator-only cleanup is exposed as Juju actions on the deployed publisher "
    "charm, not HTTP endpoints (docs/publication.md, line 29)"
)


def _stub_responses(operation: str) -> dict:
    """The single documented response of a stub operation: a 501 whose
    description matches the body the handler returns."""
    return {
        "501": {
            "description": (
                f"{operation} is not implemented in this prototype; the detail "
                "names the docs/publication.md section specifying the real "
                "behaviour"
            ),
            "content": {"application/json": {"schema": _ERROR_SCHEMA}},
        }
    }


def _not_implemented(operation: str, section: str) -> JSONResponse:
    return JSONResponse(
        {"detail": f"{operation} is not implemented in this prototype; {section}"},
        status_code=501,
    )


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/v1/publication/token/exchange",
    status_code=501,
    responses=_stub_responses("token exchange"),
)
def token_exchange() -> JSONResponse:
    return _not_implemented("token exchange", _TOKEN_EXCHANGE_SECTION)


@app.post(
    "/v1/publication/releases/begin",
    status_code=501,
    responses=_stub_responses("Begin"),
)
def releases_begin() -> JSONResponse:
    return _not_implemented("Begin", _OPERATIONS_SECTION)


@app.post(
    "/v1/publication/releases/{release_id}/batches",
    status_code=501,
    responses=_stub_responses("Upload batch"),
)
def upload_batch(release_id: str) -> JSONResponse:
    return _not_implemented("Upload batch", _OPERATIONS_SECTION)


@app.post(
    "/v1/publication/releases/{release_id}/seal",
    status_code=501,
    responses=_stub_responses("Seal and verify"),
)
def seal(release_id: str) -> JSONResponse:
    return _not_implemented("Seal and verify", _OPERATIONS_SECTION)


@app.post(
    "/v1/publication/releases/{release_id}/activate",
    status_code=501,
    responses=_stub_responses("Activate"),
)
def activate(release_id: str) -> JSONResponse:
    return _not_implemented("Activate", _OPERATIONS_SECTION)


@app.get(
    "/v1/publication/releases/{release_id}",
    status_code=501,
    responses=_stub_responses("Inspect"),
)
def inspect(release_id: str) -> JSONResponse:
    return _not_implemented("Inspect", _OPERATIONS_SECTION)


def custom_openapi() -> dict:
    """The OpenAPI document, with the unreachable auto-422s stripped.

    FastAPI documents a 422 on every route with a path parameter, but
    release_id is an unconstrained str, so those responses can never occur
    and are removed here. Cached on app.openapi_schema, like FastAPI's own
    openapi() would.
    """
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    for path, path_item in schema["paths"].items():
        if "{release_id}" not in path:
            continue
        for operation in path_item.values():
            if isinstance(operation, dict):
                operation.get("responses", {}).pop("422", None)
    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi
