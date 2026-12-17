"""The local web interface. It can change your cloud account, so only you may use it.

It listens on this computer only. Other websites that you visit could still try to call it from your
browser, so every request needs a secret that only the opened page knows, and the right host name.
"""

import secrets
import threading
from importlib.resources import files
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .clouds import CLOUDS
from .project import Project, ProjectError
from .settings import Settings, example


class Confirmation(BaseModel):
    name: str


class PlanRequest(BaseModel):
    remove: bool = False


class Job:
    """The work in progress. There is only one: two Terraform runs would disturb each other."""

    def __init__(self):
        self.lock = threading.Lock()
        self.clear(None)

    def clear(self, project):
        self.project, self.lines, self.error, self.result = project, [], None, None

    def start(self, project, work):
        if not self.lock.acquire(blocking=False):
            raise HTTPException(409, "Wait until the current work ends.")
        self.clear(project)
        threading.Thread(target=self.run, args=[work]).start()

    def run(self, work):
        try:
            self.result = work(self.lines.append)
        except ProjectError as error:
            self.error = str(error)
        except Exception as error:  # show it, rather than wait for ever
            self.error = f"{type(error).__name__}: {error}"
        finally:
            self.lock.release()

    def describe(self):
        return {
            "project": self.project,
            "running": self.lock.locked(),
            "lines": list(self.lines),
            "error": self.error,
            "result": self.result,
        }


def create_app(token, port):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    def check_caller(request: Request, x_doorman_token: Annotated[str, Header()] = ""):
        if request.headers.get("host") not in hosts:
            raise HTTPException(403, "Open the interface on this computer.")
        if not secrets.compare_digest(x_doorman_token.encode(), token.encode()):
            raise HTTPException(403, "Open the address that the command `doorman` printed.")

    app = FastAPI(
        title="Doorman", dependencies=[Depends(check_caller)], docs_url=None, openapi_url=None
    )
    job = Job()

    @app.exception_handler(ProjectError)
    def show_error(request, error):
        return JSONResponse({"detail": str(error)}, 400)

    @app.get("/api/clouds")
    def list_clouds():
        return [
            {
                "id": cloud.id,
                "label": cloud.label,
                "example_region": cloud.example_region,
                "sign_in": cloud.sign_in,
                "install": cloud.install,
                "example": example(cloud.id),
            }
            for cloud in CLOUDS.values()
        ]

    @app.get("/api/clouds/{cloud}/status")
    def get_status(cloud: str):
        if cloud not in CLOUDS:
            raise HTTPException(404, "Unknown cloud.")
        return CLOUDS[cloud].status()

    @app.get("/api/projects")
    def list_projects():
        return Project.list_names()

    @app.put("/api/projects")
    def save_project(settings: Settings):
        if job.lock.locked():
            raise HTTPException(409, "Wait until the current work ends.")
        return describe(Project.save(settings))

    @app.get("/api/projects/{name}")
    def get_project(name: str):
        return describe(Project.open(name))

    @app.post("/api/projects/{name}/plan")
    def plan(name: str, body: PlanRequest):
        project = Project.open(name)
        job.start(name, lambda report: project.plan(body.remove, report))

    @app.post("/api/projects/{name}/apply")
    def apply(name: str, body: Confirmation):
        if body.name != name:
            raise HTTPException(400, "Type the name of the application to confirm.")
        project = Project.open(name)
        job.start(name, lambda report: project.apply(report))

    @app.post("/api/projects/{name}/verify")
    def verify(name: str):
        project = Project.open(name)
        job.start(name, lambda report: project.verify())

    @app.get("/api/job")
    def get_job():
        return job.describe()

    web = files(__package__) / "web"
    if web.is_dir():  # missing only while you develop: see CONTRIBUTING.md
        app.mount("/", StaticFiles(directory=str(web), html=True))
    return app


def describe(project):
    deployed = project.is_deployed()
    return {
        "settings": project.settings.model_dump(),
        "files": project.read_files(),
        "deployed": deployed,
        "url": project.read_outputs().get("url") if deployed else None,
    }
