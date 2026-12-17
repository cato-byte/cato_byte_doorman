"""Forward a request to the application, and its reply to the browser."""

import httpx
from starlette.background import BackgroundTask
from starlette.responses import PlainTextResponse, StreamingResponse

from .http import make_client

# These headers describe one connection, so they must not be copied to the next one.
CONNECTION_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}
# The application must be able to trust these, so the browser cannot choose them.
CONTROLLED_HEADERS = {"authorization", "host", "cookie", "forwarded"}


class Proxy:
    def __init__(self, app_url, public_url, cookie_prefix):
        self.public_url = httpx.URL(public_url)
        self.cookie_prefix = cookie_prefix
        self.client = make_client(base_url=app_url, timeout=httpx.Timeout(10, read=300))

    async def forward(self, request, token):
        path = request.scope["raw_path"].partition(b"?")[0]
        url = httpx.URL(path=path.decode("ascii"), query=request.scope["query_string"])
        has_body = "content-length" in request.headers or "transfer-encoding" in request.headers
        outgoing = self.client.build_request(
            request.method,
            url,
            headers=self.choose_headers(request, token),
            content=request.stream() if has_body else None,
        )
        try:
            reply = await self.client.send(outgoing, stream=True)
        except httpx.TransportError:
            return PlainTextResponse("The application does not answer.", 502)

        response = StreamingResponse(
            reply.aiter_raw(), reply.status_code, background=BackgroundTask(reply.aclose)
        )
        response.raw_headers = [
            (name.lower(), value)
            for name, value in reply.headers.raw
            if name.decode().lower() not in CONNECTION_HEADERS
        ]
        return response

    def choose_headers(self, request, token):
        headers = [
            (name, value)
            for name, value in request.headers.items()
            if name not in CONNECTION_HEADERS | CONTROLLED_HEADERS
            and not name.startswith("x-forwarded-")
        ]
        cookies = [
            cookie.strip()
            for cookie in request.headers.get("cookie", "").split(";")
            if cookie.strip() and not cookie.strip().startswith(self.cookie_prefix)
        ]
        if cookies:
            headers.append(("cookie", "; ".join(cookies)))
        return [
            *headers,
            ("authorization", f"Bearer {token}"),
            ("x-forwarded-host", self.public_url.netloc.decode()),
            ("x-forwarded-proto", self.public_url.scheme),
        ]
