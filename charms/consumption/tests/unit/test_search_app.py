"""Unit tests for the consumption search API workload (TestClient).

Covers the origin-allowlist contract from docs/consumption.md:40 (including
the preflight/actual parity and the Vary: Origin-on-rejection requirement)
and the search input matrix (422 on invalid identifiers, DSL or wildcard q;
501 on every valid request; never 200-empty).
"""

import pytest
from fastapi.testclient import TestClient

ACCEPTED_ORIGIN = "https://docs.ubuntu.com"
ALLOWLIST = "canonical.com,ubuntu.com,snapcraft.io"


@pytest.fixture
def client(app_module):
    return TestClient(app_module.app)


def _no_allow_headers(response):
    return [name for name in response.headers if name.lower().startswith("access-control-allow")]


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "origin",
    [
        "https://docs.ubuntu.com",
        "https://ubuntu.com",
        "https://snapcraft.io",
        "https://deep.sub.canonical.com",
        "https://docs.ubuntu.com:443",
    ],
)
def test_accepted_origins_on_get(client, allowlist, origin):
    response = client.get(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1"},
        headers={"Origin": origin},
    )
    assert response.status_code == 501
    assert response.json() == {"detail": "search execution not implemented in this prototype"}
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["vary"] == "Origin"


@pytest.mark.parametrize(
    "origin",
    [
        "https://notubuntu.com",
        "https://ubuntu.com.example.org",
        "http://docs.ubuntu.com",
        "https://docs.ubuntu.com:8443",
        "https://ubuntu.com/some/path",
        "null",
        "not a url",
        "https://user@ubuntu.com",
        "https://docs.ubuntu.com https://snapcraft.io",
        "",
        # malformed origins accepted by a lenient parser (adversarial review):
        # empty query/fragment components, empty or zero-padded ports, and
        # hostnames outside the bare-label grammar
        "https://docs.ubuntu.com#",
        "https://docs.ubuntu.com?",
        "https://ubuntu.com:",
        "https://docs.ubuntu.com:0443",
        "https://evil.com;.ubuntu.com",
        "https://evil.com\\.ubuntu.com",
        "https://evil.com%00.ubuntu.com",
        "https://a_b!.ubuntu.com",
        "https://..ubuntu.com",
        "https://-x.ubuntu.com",
    ],
)
@pytest.mark.parametrize("method", ["get", "options"])
def test_rejected_origins_on_get_and_preflight(client, allowlist, origin, method):
    request = getattr(client, method)
    response = request(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1"},
        headers={"Origin": origin},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "origin not allowed"}
    # rejections keep Vary: Origin but never leak Access-Control-Allow-*
    assert response.headers["vary"] == "Origin"
    assert _no_allow_headers(response) == []


@pytest.mark.parametrize("method", ["get", "options"])
def test_missing_origin_rejected(client, allowlist, method):
    response = getattr(client, method)(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1"},
    )
    assert response.status_code == 403
    assert response.headers["vary"] == "Origin"
    assert _no_allow_headers(response) == []


@pytest.mark.parametrize("method", ["get", "options"])
def test_duplicate_origin_headers_rejected(client, allowlist, method):
    request = getattr(client, method)
    for headers in (
        [("origin", "https://docs.ubuntu.com"), ("origin", "https://evil.com")],
        [("origin", "https://evil.com"), ("origin", "https://docs.ubuntu.com")],
    ):
        response = request(
            "/v1/search",
            params={"q": "install", "project": "docs", "version": "2.1"},
            headers=headers,
        )
        assert response.status_code == 403
        assert response.headers["vary"] == "Origin"
        assert _no_allow_headers(response) == []


@pytest.mark.parametrize("method", ["get", "options"])
def test_empty_allowlist_denies_all(client, app_module, monkeypatch, method):
    monkeypatch.delenv(app_module.ALLOWLIST_ENV, raising=False)
    response = getattr(client, method)(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1"},
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 403
    assert response.headers["vary"] == "Origin"
    assert _no_allow_headers(response) == []


def test_accepted_preflight(client, allowlist):
    response = client.options("/v1/search", headers={"Origin": ACCEPTED_ORIGIN})
    assert response.status_code == 204
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["access-control-allow-methods"] == "GET, OPTIONS"
    assert response.headers["access-control-allow-headers"] == "content-type"
    assert response.headers["vary"] == "Origin"
    assert "*" not in response.headers["access-control-allow-origin"]


@pytest.mark.parametrize(
    "params",
    [
        {"project": "docs", "version": "2.1"},  # missing q
        {"q": "", "project": "docs", "version": "2.1"},  # empty q
        {"q": "x" * 257, "project": "docs", "version": "2.1"},  # q too long
        {"q": "install", "version": "2.1"},  # missing project
        {"q": "install", "project": "Bad_Project", "version": "2.1"},
        {"q": "install", "project": "-bad", "version": "2.1"},
        {"q": "install", "project": "docs"},  # missing version
        {"q": "install", "project": "docs", "version": "/etc"},
        {"q": "install", "project": "docs", "version": ".hidden"},
    ],
)
def test_invalid_parameters_rejected_as_422(client, allowlist, params):
    response = client.get("/v1/search", params=params, headers={"Origin": ACCEPTED_ORIGIN})
    assert response.status_code == 422
    assert response.json() == {"detail": "invalid search parameters"}
    # responses to accepted origins still echo the origin and vary
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["vary"] == "Origin"


@pytest.mark.parametrize(
    "q",
    [
        "*",  # wildcard expression
        "docs:*",
        '{"query": {"match_all": {}}}',  # raw search DSL
        '["bool", {"must": []}]',
    ],
)
def test_wildcards_and_dsl_rejected_as_422(client, allowlist, q):
    response = client.get(
        "/v1/search",
        params={"q": q, "project": "docs", "version": "2.1"},
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "invalid search parameters"}


@pytest.mark.parametrize("scope", [None, "version"])
def test_version_scope_returns_501(client, allowlist, scope):
    params = {"q": "install", "project": "docs", "version": "2.1"}
    if scope is not None:
        params["scope"] = scope
    response = client.get("/v1/search", params=params, headers={"Origin": ACCEPTED_ORIGIN})
    assert response.status_code == 501
    assert response.json() == {"detail": "search execution not implemented in this prototype"}
    assert response.headers["access-control-allow-origin"] == ACCEPTED_ORIGIN
    assert response.headers["vary"] == "Origin"


@pytest.mark.parametrize("scope", ["global", "global:all", "docs:all", "weird selector!"])
def test_wider_scopes_return_501(client, allowlist, scope):
    response = client.get(
        "/v1/search",
        params={"q": "install", "project": "docs", "version": "2.1", "scope": scope},
        headers={"Origin": ACCEPTED_ORIGIN},
    )
    assert response.status_code == 501
    assert response.json() == {"detail": "wider search scopes are not implemented in this prototype"}
