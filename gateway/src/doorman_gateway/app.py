"""The routes of the gateway.

Everything goes to the application, except the addresses that start with /_doorman.
"""

import json
import secrets
import time
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse
from starlette.routing import Route

from .http import make_client
from .provider import Provider, SignInError
from .proxy import Proxy
from .sessions import Sessions, read_end

# With the prefix __Host-, the browser only accepts a cookie from this exact site, over HTTPS.
COOKIE_PREFIX = "__Host-doorman"
SESSION_COOKIE = f"{COOKIE_PREFIX}-session"
ATTEMPT_COOKIE = f"{COOKIE_PREFIX}-attempt"
ATTEMPT_SECONDS = 600

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
EVERY_METHOD = [*SAFE_METHODS, "POST", "PUT", "PATCH", "DELETE"]


class Gateway:
    def __init__(self, config):
        self.config = config
        self.callback = f"{config.public_url}/_doorman/callback"
        self.client = make_client(timeout=20)
        self.provider = Provider(config, self.client)
        self.sessions = Sessions(config.session_hours)
        self.proxy = Proxy(config.app_url, config.public_url, COOKIE_PREFIX)

    # ---------- Sign in and out ----------

    async def start_sign_in(self, request):
        """Send the person to the identity provider, and remember this attempt in a cookie."""
        attempt = {name: secrets.token_urlsafe(32) for name in ("state", "nonce", "verifier")}
        address = await self.provider.sign_in_url(self.callback, **attempt)
        response = RedirectResponse(address, 302)
        attempt["page"] = find_page(request)
        add_cookie(response, ATTEMPT_COOKIE, json.dumps(attempt).encode().hex(), ATTEMPT_SECONDS)
        return response

    async def finish_sign_in(self, request):
        """The person comes back from the identity provider with a code."""
        attempt = read_attempt(request)
        state = request.query_params.get("state", "")
        if attempt is None or not secrets.compare_digest(state, attempt["state"]):
            raise SignInError("This sign-in has expired, or it started in another browser.")
        if "code" not in request.query_params:
            raise SignInError("The identity provider refused the sign-in.")

        tokens = await self.provider.exchange_code(
            request.query_params["code"], self.callback, attempt["nonce"], attempt["verifier"]
        )
        response = RedirectResponse(attempt["page"], 303)
        add_cookie(response, SESSION_COOKIE, self.sessions.open(tokens), self.sessions.duration)
        remove_cookie(response, ATTEMPT_COOKIE)
        return response

    async def sign_out(self, request):
        if is_from_another_site(request, self.config.public_url):
            return refuse_other_site()
        session = self.sessions.close(request.cookies.get(SESSION_COOKIE))
        address = await self.provider.sign_out_url(session.tokens) if session else "/"
        response = RedirectResponse(address, 303)
        remove_cookie(response, SESSION_COOKIE)
        return response

    # ---------- Everything else ----------

    async def forward(self, request):
        session = self.sessions.find(request.cookies.get(SESSION_COOKIE))
        token = session and await self.find_token(session)
        if not token:
            if is_page(request):
                return await self.start_sign_in(request)
            return JSONResponse({"detail": "Sign in first: reload the page."}, 401)

        if request.method not in SAFE_METHODS and is_from_another_site(
            request, self.config.public_url
        ):
            return refuse_other_site()
        return await self.proxy.forward(request, token)

    async def find_token(self, session):
        """Return the token for the application, renewed if needed, or None."""
        async with session.lock:
            if session.tokens_end < time.time():
                tokens = await self.provider.renew(session.tokens)
                if tokens is None:
                    return None
                session.tokens, session.tokens_end = tokens, read_end(tokens)
        return session.tokens.get(self.config.forwarded_token)


def create_app(config):
    gateway = Gateway(config)

    @asynccontextmanager
    async def run(app):
        yield
        await gateway.client.aclose()
        await gateway.proxy.client.aclose()

    return Starlette(
        routes=[
            Route("/_doorman/health", lambda request: PlainTextResponse("ok")),
            Route("/_doorman/callback", gateway.finish_sign_in),
            Route("/_doorman/sign-out", gateway.sign_out, methods=["POST"]),
            Route("/{path:path}", gateway.forward, methods=EVERY_METHOD),
        ],
        exception_handlers={SignInError: show_sign_in_error},
        lifespan=run,
    )


def show_sign_in_error(request, error):
    return PlainTextResponse(f"{error} Go back to the first page to try again.", 403)


# ---------- What the browser sends ----------


def is_page(request):
    """Tell a page that a person opens from the calls that a page makes."""
    return request.method == "GET" and "text/html" in request.headers.get("accept", "")


def find_page(request):
    """Return the page to show after the sign-in: always on this site."""
    page = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    return "/" + page.lstrip("/\\")


def is_from_another_site(request, public_url):
    """Detect a change that another website tries to make with the person's cookie (CSRF).

    Browsers always send one of these headers with a change. A request without them does not come
    from a page, so it cannot borrow a cookie.
    """
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    return origin is not None and origin != public_url


def refuse_other_site():
    return JSONResponse({"detail": "This request comes from another website."}, 403)


def read_attempt(request):
    try:
        return json.loads(bytes.fromhex(request.cookies[ATTEMPT_COOKIE]))
    except (KeyError, ValueError):
        return None


# ---------- Cookies ----------


def add_cookie(response, name, value, seconds):
    """JavaScript cannot read the cookie, and other sites cannot send it with a change."""
    response.set_cookie(
        name, value, max_age=seconds, path="/", secure=True, httponly=True, samesite="lax"
    )


def remove_cookie(response, name):
    response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="lax")
