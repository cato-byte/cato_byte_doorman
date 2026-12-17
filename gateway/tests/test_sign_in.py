import base64
import hashlib

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from doorman_gateway.app import SESSION_COOKIE
from doorman_gateway.config import Config
from doorman_gateway.provider import Provider

from .conftest import PAGE, finish, sign_in, start


def test_sends_the_person_to_the_provider_then_back_to_the_page(browser, world):
    response = sign_in(browser, world, "/reports?year=2026")
    assert response.headers["location"] == "/reports?year=2026"
    assert browser.get("/reports", headers=PAGE).text == "hello"


def test_proves_that_the_same_browser_finishes_the_sign_in(browser, world):
    query = start(browser, world)
    finish(browser, query["state"])
    [form] = world.token_requests
    digest = hashlib.sha256(form["code_verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == query["code_challenge"]
    assert form["client_secret"] == "client-secret"
    assert form["redirect_uri"] == query["redirect_uri"] == "https://app.test/_doorman/callback"


def test_the_browser_never_receives_a_token(browser, world):
    response = sign_in(browser, world)
    cookie = next(c for c in response.headers.get_list("set-cookie") if SESSION_COOKIE in c)
    for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert attribute in cookie
    assert "Domain" not in cookie
    everything = response.text + str(response.headers)
    assert "access-" not in everything and "refresh-" not in everything


def test_refuses_the_wrong_state(browser, world):
    start(browser, world)
    assert finish(browser, "wrong").status_code == 403
    assert not world.token_requests


def test_refuses_a_callback_without_an_attempt(browser):
    assert finish(browser, "").status_code == 403


@pytest.mark.parametrize(
    "claims",
    [
        {"nonce": "from another sign-in"},
        {"aud": "another application"},
        {"iss": "https://attacker.test"},
        {"exp": 1},
    ],
)
def test_refuses_a_wrong_identity_token(browser, world, claims):
    world.claims = claims
    assert finish(browser, start(browser, world)["state"]).status_code == 403
    assert SESSION_COOKIE not in browser.cookies


def test_refuses_an_identity_token_with_another_signature(browser, world, monkeypatch):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims = {"iss": "https://identity.test", "aud": "gateway", "sub": "a", "iat": 1, "exp": 2**32}
    query = start(browser, world)
    token = jwt.encode(claims | {"nonce": query["nonce"]}, other, algorithm="RS256")
    monkeypatch.setattr(world, "make_id_token", lambda: token)
    assert finish(browser, query["state"]).status_code == 403


@pytest.mark.parametrize("page", ["//attacker.test", "/\\attacker.test"])
def test_never_sends_the_person_to_another_site(browser, world, page):
    location = sign_in(browser, world, f"https://app.test{page}").headers["location"]
    assert location.startswith("/")
    assert not location.startswith(("//", "/\\"))


def test_renews_the_tokens(browser, world):
    world.expires_in = 0
    sign_in(browser, world)
    world.expires_in = 3600
    browser.get("/")
    browser.get("/")
    assert [form["grant_type"] for form in world.token_requests] == [
        "authorization_code",
        "refresh_token",
    ]
    assert world.app_requests[-1].headers["authorization"] == "Bearer access-2"


def test_asks_to_sign_in_again_when_the_renewal_fails(browser, world):
    world.expires_in = 0
    sign_in(browser, world)
    world.refuses = True
    assert browser.get("/data").status_code == 401
    assert browser.get("/", headers=PAGE).status_code == 302


def test_signs_out_here_and_at_the_provider(browser, world):
    sign_in(browser, world)
    number = browser.cookies[SESSION_COOKIE]
    response = browser.post("/_doorman/sign-out", headers={"origin": "https://app.test"})
    assert response.headers["location"].startswith("https://identity.test/logout?")
    stolen = {"cookie": f"{SESSION_COOKIE}={number}"}
    assert browser.get("/data", headers=stolen).status_code == 401


async def use_azure_identity(provider):
    provider.ask_azure_identity = lambda: "signed-by-azure"
    return await provider.prove_identity()


def test_needs_no_secret_on_azure():
    import asyncio

    config = Config(
        public_url="https://app.test",
        app_url="http://private.test",
        issuer="https://identity.test",
        client_id="gateway",
        client_identity="azure",
    )
    proof = asyncio.run(use_azure_identity(Provider(config, None)))
    assert proof["client_assertion"] == "signed-by-azure"
    assert "client_secret" not in proof


@pytest.mark.parametrize(
    "change",
    [{"public_url": "http://app.test"}, {"client_secret": None}, {"client_identity": "azure"}],
)
def test_refuses_an_unsafe_configuration(change):
    settings = {
        "public_url": "https://app.test",
        "app_url": "http://private.test",
        "issuer": "https://identity.test",
        "client_id": "gateway",
        "client_secret": "client-secret",
    }
    with pytest.raises(ValueError):
        Config(**settings | change)
