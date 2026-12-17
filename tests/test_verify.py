import socket

import httpx
import pytest

from cato_byte_doorman.verify import verify

OUTPUTS = {"url": "https://app.test", "sign_in_host": "identity.test", "private_addresses": {}}


def closed(request):
    """A well protected application."""
    if request.method == "GET" and "text/html" in request.headers["accept"]:
        return httpx.Response(302, headers={"location": "https://identity.test/authorize"})
    return httpx.Response(401)


def run(handler, **addresses):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return verify(OUTPUTS | {"private_addresses": addresses}, client)


def test_accepts_closed_doors():
    assert all(result["passed"] for result in run(closed))


def test_finds_an_open_application():
    results = run(lambda request: httpx.Response(200, text="private data"))
    assert not any(result["passed"] for result in results)


def test_a_silent_application_proves_nothing():
    def fail(request):
        raise httpx.ConnectError("refused")

    assert not any(result["passed"] for result in run(fail))


def test_a_redirection_must_lead_to_the_right_sign_in():
    elsewhere = {"location": "https://identity.test.attacker.test/"}
    results = run(lambda request: httpx.Response(302, headers=elsewhere))
    assert not any(result["passed"] for result in results)


def test_finds_an_open_port():
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        assert not run(closed, database=f"127.0.0.1:{port}")[-1]["passed"]
    assert run(closed, database=f"127.0.0.1:{port}")[-1]["passed"]


@pytest.mark.parametrize(("status", "passed"), [(404, True), (200, False), (500, False)])
def test_a_private_https_address_must_lead_nowhere(status, passed):
    def handle(request):
        if request.url.host == "private.test":
            return httpx.Response(status)
        return closed(request)

    assert run(handle, application="https://private.test")[-1]["passed"] is passed
