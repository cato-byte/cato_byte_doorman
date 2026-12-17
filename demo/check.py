"""Sign in to the running demo as a browser does, and check what each side receives."""

import re
import sys
import time
from html import unescape
from http.cookiejar import CookieJar, DefaultCookiePolicy

import httpx

GATEWAY = "http://localhost:8000"
PROVIDER = "http://keycloak.localhost:8081/realms/demo"


class BrowserPolicy(DefaultCookiePolicy):
    """Accept cookies as a browser does: without looking at their version, and with "secure" cookies
    over HTTP on this computer."""

    def set_ok_version(self, cookie, request):
        return True

    def return_ok_version(self, cookie, request):
        return True


cookies = CookieJar(BrowserPolicy(secure_protocols=("http", "https")))
browser = httpx.Client(
    cookies=cookies, follow_redirects=True, headers={"accept": "text/html"}, timeout=30
)


def wait_for(address):
    for _ in range(120):
        try:
            if httpx.get(address).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(1)
    sys.exit(f"{address} does not answer.")


wait_for(f"{GATEWAY}/_doorman/health")
wait_for(f"{PROVIDER}/.well-known/openid-configuration")

assert httpx.get(f"{GATEWAY}/data").status_code == 401
print("Without sign-in, the application is closed: OK")

page = browser.get(f"{GATEWAY}/reports?year=2026")
assert page.url.host == "keycloak.localhost", page.url
form = unescape(re.search(r'action="([^"]+)"', page.text)[1])
page = browser.post(form, data={"username": "ada", "password": "ada"})
assert str(page.url) == f"{GATEWAY}/reports?year=2026", page.text
print("Ada signs in and comes back to the page: OK")

assert "Authorization: Bearer ey" in page.text
assert "doorman" not in "".join(re.findall(r"Cookie: .*", page.text))
assert not any(
    cookie.value.startswith("ey") for cookie in cookies if "doorman" in cookie.name
)
print("The application receives a token, the browser only a cookie: OK")

assert (
    browser.post(GATEWAY, headers={"origin": "https://attacker.test"}).status_code
    == 403
)
print("Another website cannot act for Ada: OK")

browser.post(
    f"{GATEWAY}/_doorman/sign-out", headers={"origin": GATEWAY}, follow_redirects=False
)
assert browser.get(f"{GATEWAY}/data", headers={"accept": "*/*"}).status_code == 401
print("Sign out: OK")
