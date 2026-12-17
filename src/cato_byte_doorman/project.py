"""One application: a folder with its settings, its Terraform files, its plan and its state.

The order never changes: save the settings, plan, read the plan, then apply exactly that plan.
"""

import json
import shutil
import subprocess
from importlib.resources import as_file, files
from pathlib import Path

from .explain import explain
from .settings import read_settings
from .verify import verify

FOLDER = Path.home() / ".cato-byte-doorman"
SETTINGS = "doorman.json"
PLAN = "doorman.tfplan"


class ProjectError(Exception):
    """Something that the person can correct."""


class Project:
    def __init__(self, name):
        self.name = name
        self.folder = FOLDER / name

    # ---------- Settings and files ----------

    @classmethod
    def save(cls, settings):
        """Write the settings and the Terraform files. An older plan is no longer valid."""
        project = cls(settings.name)
        if project.exists() and project.settings.cloud != settings.cloud and project.is_deployed():
            raise ProjectError("Remove this application from its cloud before you choose another.")

        project.folder.mkdir(parents=True, exist_ok=True)
        project.folder.chmod(0o700)  # the state describes your account
        for old in [*project.folder.glob("*.tf"), project.folder / PLAN]:
            old.unlink(missing_ok=True)
        with as_file(files(__package__) / "terraform" / settings.cloud) as module:
            for file in module.glob("*.tf"):
                shutil.copy(file, project.folder)
        project.write(SETTINGS, settings.model_dump())
        project.write("terraform.tfvars.json", settings.to_terraform())
        return project

    @classmethod
    def open(cls, name):
        project = cls(name)
        if name not in cls.list_names():  # also refuses names such as ../..
            raise ProjectError(f"There is no application named {name}.")
        return project

    @staticmethod
    def list_names():
        return sorted(path.parent.name for path in FOLDER.glob(f"*/{SETTINGS}"))

    def exists(self):
        return (self.folder / SETTINGS).exists()

    @property
    def settings(self):
        return read_settings(json.loads((self.folder / SETTINGS).read_text(encoding="utf-8")))

    def read_files(self):
        """Return {name: content} of the Terraform files, to show them."""
        return {
            path.name: path.read_text(encoding="utf-8") for path in sorted(self.folder.glob("*.tf"))
        }

    def write(self, name, content):
        text = json.dumps(content, indent=2, ensure_ascii=False)
        (self.folder / name).write_text(text, encoding="utf-8")

    # ---------- Terraform ----------

    def plan(self, remove=False, report=print):
        """Prepare the changes without making them. `remove` prepares to delete everything."""
        (self.folder / PLAN).unlink(missing_ok=True)
        self.terraform("init", "-input=false", report=report)
        options = ["-destroy"] if remove else []
        self.terraform("plan", "-input=false", f"-out={PLAN}", *options, report=report)
        return self.explain_plan()

    def explain_plan(self):
        """Describe the waiting plan, or return None."""
        if not (self.folder / PLAN).exists():
            return None
        return explain(json.loads(self.read_terraform("show", "-json", PLAN)))

    def apply(self, report=print):
        """Make the planned changes, and no other: Terraform refuses a plan that is out of date."""
        if not (self.folder / PLAN).exists():
            raise ProjectError("Make a plan and read it first.")
        try:
            self.terraform("apply", "-input=false", PLAN, report=report)
        finally:
            (self.folder / PLAN).unlink()  # a plan only works once

    def read_outputs(self):
        outputs = json.loads(self.read_terraform("output", "-json"))
        return {name: output["value"] for name, output in outputs.items()}

    def is_deployed(self):
        state = self.folder / "terraform.tfstate"
        return state.exists() and bool(json.loads(state.read_text(encoding="utf-8"))["resources"])

    def verify(self):
        if not self.is_deployed():
            raise ProjectError("This application is not deployed yet.")
        return verify(self.read_outputs())

    def terraform(self, *arguments, report):
        """Run Terraform, and send each line to `report` as it comes."""
        with subprocess.Popen(
            ["terraform", *arguments, "-no-color"],
            cwd=self.folder,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        ) as process:
            for line in process.stdout:
                report(line.rstrip())
        if process.returncode != 0:
            raise ProjectError("Terraform stopped. The lines above say why.")

    def read_terraform(self, *arguments):
        command = ["terraform", *arguments]
        result = subprocess.run(command, cwd=self.folder, capture_output=True, text=True)
        if result.returncode != 0:
            raise ProjectError(result.stderr.strip())
        return result.stdout
