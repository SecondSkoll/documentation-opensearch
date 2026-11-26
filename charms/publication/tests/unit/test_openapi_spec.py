"""OpenAPI specification and runtime-contract tests for the publication workload.

Structure checks inspect the served /openapi.json document itself: the six
stub operations documented as 501-only (no fake 200s, no unreachable 422s),
the exact error-body schema, no requestBody and no security declarations,
OpenAPI 3.1 validity, and the docs UI staying off. The TestClient-to-spec
contract matrix drives bodyless requests through all six routes and
validates each observed JSON body with jsonschema against the schema
extracted from the served spec.
"""

import pytest
from fastapi.testclient import TestClient
from jsonschema import validate as validate_json_schema
from openapi_spec_validator import validate as validate_openapi

_ERROR_SCHEMA = {
    "type": "object",
    "properties": {"detail": {"type": "string"}},
    "required": ["detail"],
    "additionalProperties": False,
}

# The six declared operations, as (method, spec path).
ROUTES = [
    ("post", "/v1/publication/token/exchange"),
    ("post", "/v1/publication/releases/begin"),
    ("post", "/v1/publication/releases/{release_id}/batches"),
    ("post", "/v1/publication/releases/{release_id}/seal"),
    ("post", "/v1/publication/releases/{release_id}/activate"),
    ("get", "/v1/publication/releases/{release_id}"),
]

# The contract-matrix sweep: (method, request path, spec path).
SWEEP = [
    ("post", "/v1/publication/token/exchange", "/v1/publication/token/exchange"),
    ("post", "/v1/publication/releases/begin", "/v1/publication/releases/begin"),
    ("post", "/v1/publication/releases/r-42/batches", "/v1/publication/releases/{release_id}/batches"),
    ("post", "/v1/publication/releases/r-42/seal", "/v1/publication/releases/{release_id}/seal"),
    ("post", "/v1/publication/releases/r-42/activate", "/v1/publication/releases/{release_id}/activate"),
    ("get", "/v1/publication/releases/r-42", "/v1/publication/releases/{release_id}"),
]


@pytest.fixture(scope="module")
def client(app_module):
    return TestClient(app_module.app)


@pytest.fixture(scope="module")
def spec(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


def _declared_501_schema(spec, method, path):
    return (
        spec["paths"][path][method]["responses"]["501"]["content"]["application/json"]["schema"]
    )


# ---------------------------------------------------------------- structure


def test_openapi_json_served_with_metadata(spec):
    assert spec["openapi"] == "3.1.0"
    assert spec["info"]["title"]
    assert spec["info"]["description"]


def test_all_six_stub_operations_are_declared_exactly(spec):
    seen = {(method, path) for path, item in spec["paths"].items() for method in item}
    for method, path in ROUTES:
        assert (method, path) in seen
    # only the six stubs and /healthz; the openapi route itself stays out
    assert set(spec["paths"]) == {"/healthz", *(path for _, path in ROUTES)}


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_stub_operation_documents_501_only(spec, method, path):
    operation = spec["paths"][path][method]
    assert set(operation["responses"]) == {"501"}
    # no fake 200, and no unreachable auto-422 on the {release_id} routes
    assert "200" not in operation["responses"]
    assert "422" not in operation["responses"]
    # no request body is required or defined by this contract: an absent
    # requestBody means the stubs do not read or validate a supplied body
    # (and do not reject one) — only the declaration's absence is asserted
    # here, never a rejection behavior
    assert "requestBody" not in operation
    assert "security" not in operation


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_501_error_schema_is_exact(spec, method, path):
    assert _declared_501_schema(spec, method, path) == _ERROR_SCHEMA


def test_no_security_or_security_schemes_declared(spec):
    assert "security" not in spec
    assert "securitySchemes" not in spec.get("components", {})


def test_healthz_documents_200_only(spec):
    assert set(spec["paths"]["/healthz"]["get"]["responses"]) == {"200"}


def test_served_spec_is_valid_openapi_31(spec):
    validate_openapi(spec)


def test_interactive_docs_ui_stays_off(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


# -------------------------------------------------- TestClient-to-spec matrix


def test_bodyless_token_exchange_501_matches_the_declared_schema(client, spec):
    response = client.post("/v1/publication/token/exchange")
    assert response.status_code == 501
    body = response.json()
    validate_json_schema(
        instance=body,
        schema=_declared_501_schema(spec, "post", "/v1/publication/token/exchange"),
    )
    detail = body["detail"]
    assert "token exchange" in detail
    assert "not implemented in this prototype" in detail
    assert "docs/publication.md" in detail


@pytest.mark.parametrize(("method", "request_path", "spec_path"), SWEEP)
def test_bodyless_request_returns_501_validating_against_the_served_schema(
    client, spec, method, request_path, spec_path
):
    response = getattr(client, method)(request_path)
    assert response.status_code == 501
    validate_json_schema(
        instance=response.json(),
        schema=_declared_501_schema(spec, method, spec_path),
    )
