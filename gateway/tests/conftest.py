"""A fake identity provider and a fake application, both in memory."""

import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.testclient import TestClient

from doorman_gateway import app as gateway_app
from doorman_gateway.config import Config

ISSUER = "https://identity.test"
PUBLIC = "https://app.test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PAGE = {"accept": "text/html"}


class World:
    """What the fake provider replies, and the requests that arrived."""

    def __init__(self):
        self.claims = {}  # changes in the identity token
        self.expires_in = 3600
        self.refuses = False
        self.token_requests = []
        self.app_requests = []
        self.app_reply = lambda request: httpx.Response(200, text="hello")

    async def handle(self, request):
        if request.url.host == "identity.test":
            return self.handle_provider(request)
        await request.aread()
        self.app_requests.append(request)
        reply = self.app_reply(request)
        stream = httpx.ByteStream(reply.content)  # not read yet, as on a real network
        return httpx.Response(reply.status_code, headers=reply.headers, stream=stream)

    def handle_provider(self, request):
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(
                200,
                json={
                    "issuer": ISSUER,
                    "authorization_endpoint": f"{ISSUER}/authorize",
                    "token_endpoint": f"{ISSUER}/token",
                    "end_session_endpoint": f"{ISSUER}/logout",
                    "jwks_uri": f"{ISSUER}/keys",
                },
            )
        form = {name: value for name, [value] in parse_qs(request.content.decode()).items()}
        self.token_requests.append(form)
        if self.refuses:
            return httpx.Response(400, json={"error": "invalid_grant"})
        number = len(self.token_requests)
        return httpx.Response(
            200,
            json={
                "access_token": f"access-{number}",
                "refresh_token": f"refresh-{number}",
                "id_token": self.make_id_token(),
                "expires_in": self.expires_in,
            },
        )

    def make_id_token(self):
        now = int(time.time())
        claims = {"iss": ISSUER, "aud": "gateway", "sub": "ada", "iat": now, "exp": now + 300}
        return jwt.encode(claims | self.claims, KEY, algorithm="RS256")


@pytest.fixture
def world(monkeypatch):
    world = World()
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **options: original(transport=httpx.MockTransport(world.handle), **options),
    )
    keys = SimpleNamespace(get_signing_key_from_jwt=lambda token: KEY.public_key())
    monkeypatch.setattr(jwt, "PyJWKClient", lambda address: keys)
    return world


@pytest.fixture
def app(world):
    config = Config(
        public_url=PUBLIC,
        app_url="http://private.test",
        issuer=ISSUER,
        client_id="gateway",
        client_secret="client-secret",
    )
    return gateway_app.create_app(config)


@pytest.fixture
def browser(app):
    with TestClient(app, base_url=PUBLIC, follow_redirects=False) as browser:
        yield browser


def start(browser, world, page="/"):
    """Open a page, and return what the identity provider receives."""
    response = browser.get(page, headers=PAGE)
    assert response.status_code == 302
    query = parse_qs(urlsplit(response.headers["location"]).query)
    query = {name: value for name, [value] in query.items()}
    world.claims.setdefault("nonce", query["nonce"])
    return query


def finish(browser, state):
    return browser.get("/_doorman/callback", params={"code": "the-code", "state": state})


def sign_in(browser, world, page="/"):
    world.claims.pop("nonce", None)
    response = finish(browser, start(browser, world, page)["state"])
    assert response.status_code == 303, response.text
    return response
