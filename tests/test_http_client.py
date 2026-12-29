import httpx

from app.services.http_client import TIMEOUT_SECONDS, create_client


def test_timeout_constant_is_ten_seconds():
    assert TIMEOUT_SECONDS == 10.0


def test_create_client_returns_async_client():
    client = create_client()
    assert isinstance(client, httpx.AsyncClient)


def test_create_client_read_timeout_matches_constant():
    client = create_client()
    assert client.timeout.read == TIMEOUT_SECONDS


def test_create_client_connect_timeout_matches_constant():
    client = create_client()
    assert client.timeout.connect == TIMEOUT_SECONDS
