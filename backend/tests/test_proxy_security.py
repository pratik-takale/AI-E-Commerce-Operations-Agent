import pytest

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient

from uvicorn.middleware.proxy_headers import (
    ProxyHeadersMiddleware,
)

from app.api import deps
from scripts.run_server import parse_trusted_proxies


def test_no_trusted_proxies():
    assert parse_trusted_proxies("") == []


@pytest.mark.parametrize(
    "value",
    ["*", "0.0.0.0/0", "::/0"],
)
def test_reject_unrestricted_proxy_trust(value):
    with pytest.raises(ValueError):
        parse_trusted_proxies(value)


def test_valid_trusted_proxy():
    assert parse_trusted_proxies(
        "10.0.0.1"
    ) == ["10.0.0.1/32"]


@pytest.mark.parametrize(
    "peer, forwarded, expected_ip",
    [
        (
            "203.0.113.10",
            "198.51.100.20",
            "203.0.113.10",
        ),
        (
            "10.0.0.1",
            "203.0.113.10",
            "203.0.113.10",
        ),
        (
            "10.0.0.1",
            "198.51.100.20, 203.0.113.10",
            "203.0.113.10",
        ),
    ],
)
def test_proxy_ip_rate_limiting(
    monkeypatch, peer, forwarded, expected_ip
):
    calls = []

    def capture_limit(scope, identifier, limit):
        calls.append(identifier)

    monkeypatch.setattr(
        deps,
        "enforce_rate_limit",
        capture_limit,
    )

    app = FastAPI()

    @app.get("/probe")
    def probe(
        _=Depends(deps.rate_limit_ip("login", 5))
    ):
        return {"status": "ok"}

    protected_app = ProxyHeadersMiddleware(
        app,
        trusted_hosts=["10.0.0.1"],
    )

    client = TestClient(
        protected_app,
        client=(peer, 50000),
    )

    response = client.get(
        "/probe",
        headers={
            "X-Forwarded-For": forwarded
        },
    )

    assert response.status_code == 200
    assert calls == [expected_ip]