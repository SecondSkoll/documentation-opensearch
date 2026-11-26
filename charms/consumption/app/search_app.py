"""Consumption search API workload (prototype).

FastAPI application served by uvicorn inside the consumption rock
(charms/consumption/rockcraft.yaml). The allowlist is read from the
APP_SEARCH_ORIGIN_DOMAINS environment variable, which the charm sets from its
search-origin-domains config.

Implemented here, per docs/consumption.md:
- /healthz liveness endpoint (used by the deployment recipe's completion
  test);
- the static origin allowlist contract (consumption.md:40): a single Origin
  header (duplicated headers rejected), a strict HTTPS grammar — bare
  hostname labels with an optional explicit :443, so query or fragment
  components (even empty ones), userinfo, paths, any other or zero-padded
  port and malformed hostnames are all rejected — and a normalized hostname
  equal to an allowlist entry or a suffix of "." plus that entry, enforced
  identically on preflight (OPTIONS) and actual (GET) requests. An empty
  allowlist permits none. Rejections are 403 with a generic body, no Access-Control-Allow-*
  headers, but always a Vary: Origin header so shared caches cannot replay an
  allow or deny across origins. Acceptances echo only the accepted origin and
  never "*".

Explicitly not implemented: search execution. Every validated /v1/search
request returns 501 with a generic detail; wider scopes return 501 as well.
The application never contacts a backend and never returns fake or empty
results. Raw search DSL, index names and wildcard expressions are rejected
as 422 before the 501 is reached, per consumption.md:3.

The application serves its current-behavior OpenAPI 3.1 specification at
/openapi.json; the interactive docs UIs (/docs and /redoc) remain disabled.
"""

import os
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

# The prototype exposes no interactive docs UI; it serves its OpenAPI
# specification at /openapi.json.
app = FastAPI(
    title="Documentation search — Consumption API (prototype)",
    version="0.1.0",
    description=(
        "Prototype consumption search API. The static origin allowlist is enforced "
        "on every /v1/search request (preflight and actual), /healthz is live, and "
        "every validated /v1/search request returns 501 because search execution "
        "is not implemented."
    ),
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json",
)

ALLOWLIST_ENV = "APP_SEARCH_ORIGIN_DOMAINS"

_PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_Q_MAX_LEN = 256

# Every JSON error body this app returns is exactly a single-key object
# {"detail": <string>}, so the documented error schemas are exact: `detail`
# required, no additional properties.
_ERROR_SCHEMA = {
    "type": "object",
    "properties": {"detail": {"type": "string"}},
    "required": ["detail"],
    "additionalProperties": False,
}

# OpenAPI declarations shared by the /v1/search operations. FastAPI never
# mutates what a decorator receives (each declared response is deep-copied
# before being merged into the spec), so sharing these objects between
# routes is safe.
_ORIGIN_PARAM = {
    "name": "Origin",
    "in": "header",
    "required": True,
    "description": "a single HTTPS origin on the deployment allowlist",
    "schema": {"type": "string"},
}
_VARY_HEADER = {
    "description": "the response depends on the request Origin",
    "schema": {"type": "string", "enum": ["Origin"]},
}
_ALLOW_ORIGIN_HEADER = {
    "description": "echoes the accepted origin; never `*`",
    "schema": {"type": "string"},
}
# 403 as returned by both /v1/search operations: the Origin check runs
# before any query validation, and rejections never carry
# Access-Control-Allow-* headers.
_FORBIDDEN_RESPONSE = {
    "description": (
        "origin not allowed — missing, duplicated, malformed or unlisted Origin; "
        "checked before query parameters"
    ),
    "content": {"application/json": {"schema": _ERROR_SCHEMA}},
    "headers": {"Vary": _VARY_HEADER},
}

# A single valid Origin: HTTPS, a bare hostname built from the same label
# grammar as the charm's allowlist entries (case-insensitive), and an
# optional explicit default port. Query or fragment components (even empty
# ones), userinfo, paths, any other port (zero-padded or not), and malformed
# hostnames all fail the fullmatch and are rejected.
_ORIGIN_RE = re.compile(
    r"^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?"
    r"(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*"
    r"(:443)?$",
    re.IGNORECASE,
)


def _allowlist() -> tuple[str, ...]:
    """The origin allowlist entries from the environment (empty = deny all)."""
    raw = os.environ.get(ALLOWLIST_ENV, "")
    return tuple(entry for entry in raw.split(",") if entry)


def _origin_allowed(request: Request) -> tuple[bool, str]:
    """Check the request's single Origin header against the allowlist."""
    origins = request.headers.getlist("origin")
    if len(origins) != 1:
        # Missing, or duplicated: not a single valid Origin.
        return False, ""
    origin = origins[0]
    if origin == "null" or _ORIGIN_RE.fullmatch(origin) is None:
        return False, origin
    host = origin.split("//", 1)[1].removesuffix(":443").lower()
    for domain in _allowlist():
        if host == domain or host.endswith("." + domain):
            return True, origin
    return False, origin


def _rejection() -> JSONResponse:
    """403 with Vary: Origin and no Access-Control-Allow-* headers."""
    return JSONResponse(
        {"detail": "origin not allowed"},
        status_code=403,
        headers={"Vary": "Origin"},
    )


def _accepted_headers(origin: str) -> dict[str, str]:
    return {"Access-Control-Allow-Origin": origin, "Vary": "Origin"}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.options(
    "/v1/search",
    status_code=204,
    responses={
        "204": {
            "description": (
                "preflight accepted: empty body; the CORS headers echo only the "
                "accepted origin"
            ),
            "headers": {
                "Access-Control-Allow-Origin": _ALLOW_ORIGIN_HEADER,
                "Access-Control-Allow-Methods": {
                    "description": "the methods allowed on /v1/search",
                    "schema": {"type": "string", "enum": ["GET, OPTIONS"]},
                },
                "Access-Control-Allow-Headers": {
                    "description": "the accepted request headers",
                    "schema": {"type": "string", "enum": ["content-type"]},
                },
                "Vary": _VARY_HEADER,
            },
        },
        "403": _FORBIDDEN_RESPONSE,
    },
    openapi_extra={"parameters": [_ORIGIN_PARAM]},
)
def search_preflight(request: Request) -> Response:
    allowed, origin = _origin_allowed(request)
    if not allowed:
        return _rejection()
    return Response(
        status_code=204,
        headers={
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "content-type",
            "Vary": "Origin",
        },
    )


@app.get(
    "/v1/search",
    status_code=501,
    responses={
        "403": _FORBIDDEN_RESPONSE,
        "422": {
            "description": "invalid search parameters",
            "content": {"application/json": {"schema": _ERROR_SCHEMA}},
            "headers": {
                "Access-Control-Allow-Origin": _ALLOW_ORIGIN_HEADER,
                "Vary": _VARY_HEADER,
            },
        },
        "501": {
            "description": (
                "not implemented: `search execution not implemented in this "
                "prototype` when scope is absent, empty or `version`; `wider "
                "search scopes are not implemented in this prototype` for any "
                "other scope value"
            ),
            "content": {"application/json": {"schema": _ERROR_SCHEMA}},
            "headers": {
                "Access-Control-Allow-Origin": _ALLOW_ORIGIN_HEADER,
                "Vary": _VARY_HEADER,
            },
        },
    },
    openapi_extra={
        "parameters": [
            {
                "name": "q",
                "in": "query",
                "required": True,
                "description": (
                    "search text: 1-256 characters, no `*`, and not starting with "
                    "`{` or `[` after leading whitespace — otherwise 422"
                ),
                "schema": {"type": "string", "minLength": 1, "maxLength": 256},
            },
            {
                "name": "project",
                "in": "query",
                "required": True,
                "description": (
                    "calling project slug; anything not matching the pattern is 422"
                ),
                "schema": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{0,63}$"},
            },
            {
                "name": "version",
                "in": "query",
                "required": True,
                "description": (
                    "version slug of the calling project; anything not matching the "
                    "pattern is 422"
                ),
                "schema": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"},
            },
            _ORIGIN_PARAM,
            {
                "name": "scope",
                "in": "query",
                "required": False,
                "description": (
                    "Optional. Currently any supplied string is accepted, including "
                    "empty or malformed selector values; no selector validation is "
                    "performed. Every validated request returns 501: the detail "
                    "names search execution when scope is absent, empty or "
                    "`version`, and wider scopes for any other value. The selector "
                    "grammar in the reference documentation is planned, not "
                    "enforced."
                ),
                "schema": {"type": "string"},
            },
        ]
    },
)
def search(request: Request) -> Response:
    allowed, origin = _origin_allowed(request)
    if not allowed:
        return _rejection()
    headers = _accepted_headers(origin)

    q = request.query_params.get("q")
    project = request.query_params.get("project")
    version = request.query_params.get("version")
    scope = request.query_params.get("scope")

    if (
        q is None
        or not 1 <= len(q) <= _Q_MAX_LEN
        or "*" in q
        or q.lstrip().startswith(("{", "["))
        or project is None
        or not _PROJECT_RE.fullmatch(project)
        or version is None
        or not _VERSION_RE.fullmatch(version)
    ):
        return JSONResponse(
            {"detail": "invalid search parameters"},
            status_code=422,
            headers=headers,
        )

    if scope is None or scope in ("", "version"):
        return JSONResponse(
            {"detail": "search execution not implemented in this prototype"},
            status_code=501,
            headers=headers,
        )
    return JSONResponse(
        {"detail": "wider search scopes are not implemented in this prototype"},
        status_code=501,
        headers=headers,
    )
