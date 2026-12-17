"""HTTP clients that are safe to share between people."""

from http.cookiejar import CookieJar, DefaultCookiePolicy

import httpx


def make_client(**options):
    """Make a client that forgets every cookie, and adds no header of its own.

    Usually a client keeps the cookies that it receives. Here, it would send the cookie of one
    person with the request of another.
    """
    no_cookies = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
    client = httpx.AsyncClient(cookies=no_cookies, **options)
    client.headers.clear()
    return client
