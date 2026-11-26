"""OpenAPI specification and runtime-contract tests for the consumption workload.

Two layers, kept independent on purpose:

- structure tests inspect the served /openapi.json document itself: the
  exact declared parameters, response keys, headers, the exact error-body
  schema, OpenAPI 3.1 validity, and the docs UI staying off;
- the TestClient-to-spec contract matrix drives representative requests
  through the app and validates each observed JSON body with jsonschema
  against the schema extracted from the served spec, comparing declared and
  observed headers in both directions. Tying the served document to the
  runtime is the matrix's job, not the structure tests'.
"""

import pytest
from fastapi.testclient import TestClient
from jsonschema import validate as validate_json_schema
from openapi_spec_validator import validate as validate_openapi

ACCEPTED_ORIGIN = "https://docs.ubuntu.com"

_ERROR_SCHEMA = {
    "type": "object",
    "properties": {"detail": {"type": "string"}},
    "required": ["detail"],
    "additionalProperties": False,
}


@pytest.fixture(scope="module")
def client(app_module):
    return TestClient(app_module.app)


@pytest.fixture(scope="module")
def spec(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def _operation(spec, method):
    return spec["paths"]["/v1/search"][method]


def _responses(spec, method):
    return _operation(spec, method)["responses"]


def _schema(spec, method, code):
    return _responses(spec, method)[code]["content"]["application/json"]["schema"]


def _header_names(spec, method, code):
    return set(_responses(spec, method)[code].get("headers", {}))


def _allow_headers(response):
    return [name for name in response.headers if name.lower().startswith("access-control-allow")]


# ---------------------------------------------------------------- structure


def test_openapi_json_served_with_metadata(spec):
    assert spec["openapi"] == "3.1.0"
    assert spec["info"]["title"]
    assert spec["info"]["description"]


def test_search_parameters_declared_exactly(spec):
    parameters = {p["name"]: p for p in _operation(spec, "get")["parameters"]}
    assert set(parameters) == {"q", "project", "version", "scope", "Origin"}
    for name in ("q", "project", "version"):
        assert parameters[name]["in"] == "query"
        assert parameters[name]["required"] is True
    assert parameters["Origin"]["in"] == "header"
    assert parameters["Origin"]["required"] is True
    assert parameters["q"]["schema"] == {"type": "string", "minLength": 1, "maxLength": 256}
    assert parameters["project"]["schema"] == {
        "type": "string",
        "pattern": "^[a-z0-9][a-z0-9-]{0,63}$",
    }
    assert parameters["version"]["schema"] == {
        "type": "string",
        "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$",
    }
    # scope is an unconstrained optional string: no selector grammar is
    # enforced today, so the declaration carries no enum/pattern/minLength
    # and its description states the current behavior.
    scope = parameters["scope"]
    assert scope["in"] == "query"
    assert scope["required"] is False
    assert scope["schema"] == {"type": "string"}
    assert "enum" not in scope["schema"]
    assert "pattern" not in scope["schema"]
    assert "any supplied string is accepted" in scope["description"]
    assert "501" in scope["description"]


def test_preflight_declares_only_the_origin_header(spec):
    assert [p["name"] for p in _operation(spec, "options")["parameters"]] == ["Origin"]


def test_response_keys_declared_exactly(spec):
    assert set(_responses(spec, "get")) == {"403", "422", "501"}
    assert "200" not in _responses(spec, "get")
    assert set(_responses(spec, "options")) == {"204", "403"}
    assert "content" not in _responses(spec, "options")["204"]
    assert set(spec["paths"]["/healthz"]["get"]["responses"]) == {"200"}


@pytest.mark.parametrize(
    ("method", "code"),
    [
        ("get", "403"),
        ("get", "422"),
        ("get", "501"),
        ("options", "403"),
    ],
)
def test_error_schema_is_exact(spec, method, code):
    assert _schema(spec, method, code) == _ERROR_SCHEMA


def test_response_headers_declared_exactly(spec):
    assert _header_names(spec, "get", "403") == {"Vary"}
    assert _header_names(spec, "get", "422") == {"Access-Control-Allow-Origin", "Vary"}
    assert _header_names(spec, "get", "501") == {"Access-Control-Allow-Origin", "Vary"}
    assert _header_names(spec, "options", "403") == {"Vary"}
    assert _header_names(spec, "options", "204") == {
        "Access-Control-Allow-Origin",
        "Access-Control-Allow-Methods",
        "Access-Control-Allow-Headers",
        "Vary",
    }


def test_served_spec_is_valid_openapi_31(spec):
    validate_openapi(spec)


def test_interactive_docs_ui_stays_off(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


# -------------------------------------------------- TestClient-to-spec matrix


def test_missing_origin_takes_precedence_over_query_validation(client, spec):
    # No Origin header and no query parameters at all: the origin check
    # runs before query validation, so this is 403, never 422.
    response = client.get("/v1/search")
    assert response.status_code == 403
    validate_json_schema(instance=response.json(), schema=_schema(spec, "get", "403"))
    assert _responses(spec, "get")["403"]["headers"]["Vary"]["schema"]["enum"] == ["Origin"]
    assert response.headers["vary"] == "Origin"
    assert _allow_headers(response) == []


def test_allowed_origin_422_matches_the_declared_schema(client, spec, allowlist):
    response = client.get(
        "/v1/search",
        params={"project": "docs", "version": "2.1"},  # q missing
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 422
    validate_json_schema(instance=response.json(), schema=_schema(spec, "get", "422"))
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["vary"] == "Origin"


def test_501_implicit_version_scope_matches_the_declared_schema(client, spec, allowlist):
    response = client.get(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1"},
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 501
    assert response.json() == {"detail": "search execution not implemented in this prototype"}
    validate_json_schema(instance=response.json(), schema=_schema(spec, "get", "501"))
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["vary"] == "Origin"


def test_501_empty_scope_takes_the_ordinary_detail(client, spec, allowlist):
    # scope= (empty string) is sent on the wire and read back as "", which
    # takes the same branch as an absent scope.
    response = client.get(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1", "scope": ""},
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 501
    assert response.json() == {"detail": "search execution not implemented in this prototype"}
    validate_json_schema(instance=response.json(), schema=_schema(spec, "get", "501"))
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["vary"] == "Origin"


def test_501_malformed_scope_takes_the_wider_scopes_detail(client, spec, allowlist):
    # No selector validation exists today: a malformed selector is accepted
    # and takes the wider-scopes branch, proving the unconstrained scope
    # declaration matches the runtime.
    response = client.get(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1", "scope": "weird selector!"},
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 501
    assert response.json() == {"detail": "wider search scopes are not implemented in this prototype"}
    validate_json_schema(instance=response.json(), schema=_schema(spec, "get", "501"))
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["vary"] == "Origin"


def test_preflight_204_body_is_empty_and_headers_match_the_declaration(client, spec, allowlist):
    response = client.options("/v1/search", headers={"Origin": ACCEPTED_ORIGIN})
    assert response.status_code == 204
    assert response.content == b""
    declared = _responses(spec, "options")["204"]["headers"]
    assert set(declared) == {
        "Access-Control-Allow-Origin",
        "Access-Control-Allow-Methods",
        "Access-Control-Allow-Headers",
        "Vary",
    }
    # declared header values and observed header values agree both ways
    assert declared["Access-Control-Allow-Methods"]["schema"]["enum"] == ["GET, OPTIONS"]
    assert declared["Access-Control-Allow-Headers"]["schema"]["enum"] == ["content-type"]
    assert declared["Vary"]["schema"]["enum"] == ["Origin"]
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["access-control-allow-methods"] == "GET, OPTIONS"
    assert response.headers["access-control-allow-headers"] == "content-type"
    assert response.headers["vary"] == "Origin"
