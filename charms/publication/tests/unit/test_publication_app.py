"""Unit tests for the publication API workload (TestClient).

Every stub route must return 501 and name the docs/publication.md section
that specifies the real behaviour; /healthz must return 200.
"""

import pytest


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_actions_are_juju_actions_not_http(app_module):
    # docs/publication.md line 29: operator cleanup is exposed as Juju actions
    # on the deployed publisher charm, not HTTP endpoints.
    assert "line 29" in app_module._ACTIONS_NOTE


@pytest.mark.parametrize(
    ("method", "path", "operation"),
    [
        ("post", "/v1/publication/token/exchange", "token exchange"),
        ("post", "/v1/publication/releases/begin", "Begin"),
        ("post", "/v1/publication/releases/r-42/batches", "Upload batch"),
        ("post", "/v1/publication/releases/r-42/seal", "Seal and verify"),
        ("post", "/v1/publication/releases/r-42/activate", "Activate"),
        ("get", "/v1/publication/releases/r-42", "Inspect"),
    ],
)
def test_stub_routes_return_501_naming_their_section(client, method, path, operation):
    response = getattr(client, method)(path)
    assert response.status_code == 501
    detail = response.json()["detail"]
    assert operation in detail
    assert "not implemented in this prototype" in detail
    assert "docs/publication.md" in detail


def test_token_exchange_names_token_section(client):
    response = client.post("/v1/publication/token/exchange")
    assert "lines 7-9" in response.json()["detail"]


@pytest.mark.parametrize(
    "path",
    [
        "/v1/publication/releases/begin",
        "/v1/publication/releases/r-42/batches",
        "/v1/publication/releases/r-42/seal",
        "/v1/publication/releases/r-42/activate",
        "/v1/publication/releases/r-42",
    ],
)
def test_operations_name_the_operation_table(client, path):
    response = (
        client.get(path) if path.endswith("r-42") else client.post(path)
    )
    assert "lines 19-25" in response.json()["detail"]
