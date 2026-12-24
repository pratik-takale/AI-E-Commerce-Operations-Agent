import json
import logging

import pytest

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.middleware.request_context import (
    RequestContextMiddleware,
    request_id_context,
    unexpected_error_handler,
)

from app.utils.logging_config import JSONFormatter


@pytest.fixture
def client():
    app = FastAPI()

    app.add_middleware(RequestContextMiddleware)

    app.add_exception_handler(
        Exception,
        unexpected_error_handler,
    )

    @app.get("/health")
    def health(request: Request):
        return {
            "request_id": request.state.request_id,
            "context_id": request_id_context.get(),
        }

    @app.get("/error")
    def error():
        raise RuntimeError("Private error details")

    return TestClient(
        app,
        raise_server_exceptions=False,
    )


def test_request_id_header(client):
    response = client.get("/health")

    assert response.status_code == 200

    request_id = response.headers["X-Request-ID"]

    assert len(request_id) == 32
    assert response.json()["request_id"] == request_id
    assert response.json()["context_id"] == request_id


def test_request_ids_are_unique(client):
    first = client.get("/health")
    second = client.get("/health")

    assert (
        first.headers["X-Request-ID"]
        != second.headers["X-Request-ID"]
    )


def test_client_cannot_override_request_id(client):
    response = client.get(
        "/health",
        headers={"X-Request-ID": "fake-id"},
    )

    assert response.headers["X-Request-ID"] != "fake-id"


def test_global_error_handler(client):
    response = client.get("/error")

    assert response.status_code == 500

    detail = response.json()["detail"]

    assert detail["code"] == "INTERNAL_SERVER_ERROR"
    assert detail["request_id"] == response.headers["X-Request-ID"]

    assert "Private error details" not in response.text


def test_json_log_formatter():
    record = logging.makeLogRecord(
        {
            "name": "app.http",
            "levelname": "INFO",
            "msg": "HTTP request completed",
            "request_id": "test-request-id",
            "status_code": 200,
            "duration_ms": 4.5,
        }
    )

    payload = json.loads(
        JSONFormatter().format(record)
    )

    assert payload["level"] == "INFO"
    assert payload["request_id"] == "test-request-id"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 4.5