import httpx
import pytest
from starlette.testclient import TestClient

from .conftest import PUBLIC, sign_in


def test_without_sign_in_nothing_reaches_the_application(browser, world):
    assert browser.get("/data").status_code == 401
    assert browser.post("/data", json={}).status_code == 401
    assert browser.get("/_doorman/health").text == "ok"
    assert not world.app_requests


def test_forwards_the_request_and_the_reply(browser, world):
    world.app_reply = lambda request: httpx.Response(
        201, text="made", headers=[("set-cookie", "a=1"), ("set-cookie", "b=2"), ("x-app", "yes")]
    )
    sign_in(browser, world)
    reply = browser.put("/files/a%2Fb%20c.txt?x=1&x=2", content=b"content")
    assert (reply.status_code, reply.text, reply.headers["x-app"]) == (201, "made", "yes")
    assert reply.headers.get_list("set-cookie") == ["a=1", "b=2"]

    request = world.app_requests[-1]
    assert str(request.url) == "http://private.test/files/a%2Fb%20c.txt?x=1&x=2"
    assert request.content == b"content"


def test_the_browser_cannot_choose_the_trusted_headers(browser, world):
    sign_in(browser, world)
    headers = {
        "Authorization": "Bearer forged",
        "X-Forwarded-Proto": "http",
        "X-Forwarded-User": "administrator",
    }
    browser.get("/", headers=headers)
    received = world.app_requests[-1].headers
    assert received.get_list("authorization") == ["Bearer access-1"]
    assert received["x-forwarded-proto"] == "https"
    assert "x-forwarded-user" not in received


def test_the_application_never_sees_the_cookie_of_the_gateway(browser, world):
    sign_in(browser, world)
    browser.cookies.set("theme", "dark")
    browser.get("/")
    assert world.app_requests[-1].headers["cookie"] == "theme=dark"


def test_the_cookie_of_one_person_never_reaches_another(app, world):
    """HTTP clients usually remember cookies, and the gateway shares one client."""
    world.app_reply = lambda request: httpx.Response(200, headers={"set-cookie": "user=ada"})
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as ada:
        bob = TestClient(app, base_url=PUBLIC, follow_redirects=False)
        sign_in(ada, world)
        ada.get("/")
        sign_in(bob, world)
        bob.get("/")
    assert "cookie" not in world.app_requests[-1].headers


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"sec-fetch-site": "same-origin"}, 200),
        ({"origin": PUBLIC}, 200),
        ({}, 200),
        ({"sec-fetch-site": "cross-site"}, 403),
        ({"sec-fetch-site": "same-site"}, 403),
        ({"origin": "https://attacker.test"}, 403),
        ({"origin": "null"}, 403),
    ],
)
def test_refuses_changes_from_other_sites(browser, world, headers, status):
    sign_in(browser, world)
    assert browser.post("/change", headers=headers).status_code == status


def test_says_when_the_application_is_down(browser, world):
    def fail(request):
        raise httpx.ConnectError("refused")

    world.app_reply = fail
    sign_in(browser, world)
    assert browser.get("/").status_code == 502
