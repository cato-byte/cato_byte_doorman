"""Check from the internet that the doors are closed. This computer plays the visitor."""

import socket
from urllib.parse import urlsplit

import httpx

TIMEOUT = 8


def verify(outputs, client=None):
    """Return a list of {"check", "passed", "detail"}. `outputs` comes from Terraform."""
    url, sign_in_host = outputs["url"], outputs["sign_in_host"]
    with client or httpx.Client(timeout=30) as client:
        results = [
            check_page(client, url, sign_in_host),
            check_call(client, url, sign_in_host),
            check_change(client, url, sign_in_host),
        ]
        results += [
            check_private(client, name, address)
            for name, address in outputs["private_addresses"].items()
        ]
    return results


def check_page(client, url, sign_in_host):
    reply = ask(client, "GET", url, accept="text/html")
    return result(
        "A visitor who opens the page arrives at the sign-in",
        leads_to(reply, sign_in_host),
        describe(reply),
    )


def check_call(client, url, sign_in_host):
    reply = ask(client, "GET", f"{url}/api", accept="application/json")
    return result(
        "A program without a session gets no data", is_refused(reply, sign_in_host), describe(reply)
    )


def check_change(client, url, sign_in_host):
    reply = ask(client, "POST", url, origin="https://another-site.example")
    return result(
        "Another website cannot change anything", is_refused(reply, sign_in_host), describe(reply)
    )


def check_private(client, name, address):
    check = f"The internet cannot reach the {name.replace('-', ' ')}"
    if address.startswith("https://"):  # the cloud may answer, but only that nothing is there
        reply = ask(client, "GET", address)
        return result(check, reply is None or reply.status_code in (403, 404), describe(reply))

    host, _, port = address.rpartition(":")
    try:
        socket.create_connection((host, int(port)), TIMEOUT).close()
    except OSError as error:
        return result(check, True, f"No connection: {error}")
    return result(check, False, f"{address} accepted a connection.")


def ask(client, method, url, **headers):
    try:
        return client.request(method, url, headers=headers, follow_redirects=False)
    except httpx.TransportError:
        return None


def is_refused(reply, sign_in_host):
    """No answer is not a refusal: the application may be down, and open again tomorrow."""
    return reply is not None and (reply.status_code in (401, 403) or leads_to(reply, sign_in_host))


def leads_to(reply, host):
    if reply is None or not reply.is_redirect:
        return False
    return urlsplit(reply.headers["location"]).hostname == host


def describe(reply):
    if reply is None:
        return "No answer."
    if reply.is_redirect:
        return f"Sent to {urlsplit(reply.headers['location']).hostname}."
    return f"HTTP status {reply.status_code}."


def result(check, passed, detail):
    return {"check": check, "passed": passed, "detail": detail}
