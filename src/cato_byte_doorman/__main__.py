"""Start the interface, or do one step from the terminal."""

import argparse
import json
import secrets
import shutil
import sys
import webbrowser
from pathlib import Path

import uvicorn
from pydantic import ValidationError

from . import __version__
from .project import Project, ProjectError
from .server import create_app
from .settings import read_settings


def main():
    arguments = read_arguments()
    if shutil.which("terraform") is None:
        sys.exit("Install Terraform first: https://developer.hashicorp.com/terraform/install")
    try:
        arguments.run(arguments)
    except ProjectError as error:
        sys.exit(f"Error: {error}")


def open_interface(arguments):
    token = secrets.token_urlsafe(32)
    # What follows # stays in the browser: it is never in a request or in a log.
    address = f"http://127.0.0.1:{arguments.port}/#{token}"
    print(f"Doorman is open on {address}\nPress Ctrl+C to stop it.", flush=True)
    if not arguments.no_browser:
        webbrowser.open(address)
    app = create_app(token, arguments.port)
    uvicorn.run(app, host="127.0.0.1", port=arguments.port, log_level="warning")


def save(arguments):
    try:
        settings = read_settings(json.loads(Path(arguments.file).read_text(encoding="utf-8")))
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, p['loc'][1:]))}: {p['msg']}" for p in error.errors()]
        raise ProjectError("\n".join(problems)) from error
    print(f"Saved in {Project.save(settings).folder}")


def plan(arguments):
    print_plan(Project.open(arguments.name).plan(arguments.remove))


def apply(arguments):
    project = Project.open(arguments.name)
    explanation = project.explain_plan()
    if explanation is None:
        raise ProjectError("Make a plan and read it first.")
    print_plan(explanation)
    if input(f"\nType {project.name} to make these changes: ") != project.name:
        raise ProjectError("Nothing was changed.")
    project.apply()


def verify(arguments):
    results = Project.open(arguments.name).verify()
    for result in results:
        print(f"{'OK  ' if result['passed'] else 'FAIL'} {result['check']}. {result['detail']}")
    if not all(result["passed"] for result in results):
        sys.exit(1)


def print_plan(explanation):
    print("\nCreate {create}, change {update}, delete {delete}".format(**explanation))
    for topic in explanation["topics"]:
        print(f"\n{topic['title']}: {topic['meaning']}")
        for change in topic["changes"]:
            print(f"  {change['action']:8} {change['address']}")
    for warning in explanation["warnings"]:
        print(f"\nWARNING: {warning}")


def read_arguments():
    parser = argparse.ArgumentParser(
        prog="doorman", description="Put a web application behind a sign-in and a private network."
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--port", type=int, default=8765, help="port of the interface")
    parser.add_argument("--no-browser", action="store_true", help="only print the address")
    parser.set_defaults(run=open_interface)
    commands = parser.add_subparsers(title="one step at a time, without the interface")

    command = commands.add_parser("save", help="save the settings of an application")
    command.add_argument("file", help="JSON file: see docs/settings.md")
    command.set_defaults(run=save)

    command = commands.add_parser("plan", help="prepare the changes and explain them")
    command.add_argument("name")
    command.add_argument("--remove", action="store_true", help="prepare to delete everything")
    command.set_defaults(run=plan)

    command = commands.add_parser("apply", help="make the planned changes")
    command.add_argument("name")
    command.set_defaults(run=apply)

    command = commands.add_parser("verify", help="check that the doors are closed")
    command.add_argument("name")
    command.set_defaults(run=verify)
    return parser.parse_args()


if __name__ == "__main__":
    main()
