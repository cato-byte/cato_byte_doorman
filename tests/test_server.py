import time

import pytest
from fastapi.testclient import TestClient

from cato_byte_doorman.server import create_app

from .conftest import AZURE

HEADERS = {"x-doorman-token": "token"}
ADDRESS = "http://127.0.0.1:8765"


@pytest.fixture
def client():
    return TestClient(create_app("token", 8765), base_url=ADDRESS, headers=HEADERS)


def wait(client):
    for _ in range(300):
        job = client.get("/api/job").json()
        if not job["running"]:
            return job
        time.sleep(0.1)
    raise TimeoutError


def test_only_the_opened_page_can_call_it(client):
    app = client.app
    assert client.get("/api/projects").status_code == 200
    assert TestClient(app, base_url=ADDRESS).get("/api/projects").status_code == 403
    # Another website can make its own name point to this computer (DNS rebinding).
    other_name = TestClient(app, base_url="http://attacker.test:8765", headers=HEADERS)
    assert other_name.get("/api/projects").status_code == 403


def test_every_route_needs_the_token(client):
    anonymous = TestClient(client.app, base_url=ADDRESS)
    routes = [route for route in client.app.routes if route.path.startswith("/api")]
    assert len(routes) > 5
    for route in routes:
        for method in route.methods:
            assert anonymous.request(method, route.path).status_code == 403, route.path


def test_saves_settings_and_says_what_is_wrong(client):
    assert client.put("/api/projects", json=AZURE).json()["deployed"] is False
    assert client.get("/api/projects").json() == ["search"]
    reply = client.put("/api/projects", json=AZURE | {"port": 0})
    assert reply.status_code == 422
    assert reply.json()["detail"][0]["loc"][-1] == "port"
    assert client.get("/api/projects/unknown").status_code == 400


def test_from_the_plan_to_the_removal(client, small_project):
    project = "/api/projects/search"
    client.post(f"{project}/plan", json={})
    assert wait(client)["result"]["create"] == 1

    assert client.post(f"{project}/apply", json={"name": "wrong"}).status_code == 400
    client.post(f"{project}/apply", json={"name": "search"})
    assert wait(client)["error"] is None
    assert client.get(project).json()["url"] == "https://app.test"

    client.post(f"{project}/plan", json={"remove": True})
    assert wait(client)["result"]["delete"] == 1


def test_a_failure_reaches_the_interface(client, small_project):
    client.post("/api/projects/search/apply", json={"name": "search"})
    assert "Make a plan" in wait(client)["error"]
