import httpx
import pytest

from scripts.verify_milestone1 import RetryingClient


def flaky_transport(failures: int):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] <= failures:
            raise httpx.ReadTimeout("timed out", request=request)
        return httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(handler), calls


def test_retries_once_after_network_error():
    transport, calls = flaky_transport(failures=1)
    client = RetryingClient(base_url="http://api.test", transport=transport)
    assert client.get("/api/health").json() == {"ok": True}
    assert calls["n"] == 2


def test_names_the_request_when_it_fails_twice():
    transport, calls = flaky_transport(failures=5)
    client = RetryingClient(base_url="http://rest.test/rest/v1", transport=transport)
    with pytest.raises(RuntimeError, match=r"PATCH http://rest.test/rest/v1/profiles failed twice: ReadTimeout"):
        client.patch("/profiles", json={"role": "admin"})
    assert calls["n"] == 2
