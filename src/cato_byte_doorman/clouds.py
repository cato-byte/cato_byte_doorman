"""The clouds, and whether the person is signed in.

Doorman never asks for a secret key. Each cloud has its own command to sign in; Terraform then uses
that session. We only run commands that read who the person is.
"""

import json
import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class Cloud:
    id: str
    label: str
    example_region: str
    who_am_i: tuple[str, ...]  # a command that fails if the person is not signed in
    sign_in: str
    install: str

    def status(self):
        """Return {"state": "missing", "signed out" or "ready", "account": ...}."""
        if shutil.which(self.who_am_i[0]) is None:
            return {"state": "missing", "account": None}
        try:
            result = subprocess.run(self.who_am_i, capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            return {"state": "signed out", "account": None}
        if result.returncode != 0:
            return {"state": "signed out", "account": None}
        return {"state": "ready", "account": read_account(self.id, result.stdout)}


def read_account(cloud, output):
    """Return the account that pays, if the command tells it. Never return the whole output."""
    if cloud == "gcp":
        return None  # the output is a token: forget it
    answer = json.loads(output)
    return answer.get("id") if cloud == "azure" else answer.get("Account")


CLOUDS = {
    cloud.id: cloud
    for cloud in (
        Cloud(
            id="azure",
            label="Azure",
            example_region="westeurope",
            who_am_i=("az", "account", "show", "--output", "json"),
            sign_in="az login",
            install="https://learn.microsoft.com/cli/azure/install-azure-cli",
        ),
        Cloud(
            id="aws",
            label="AWS",
            example_region="eu-west-3",
            who_am_i=("aws", "sts", "get-caller-identity", "--output", "json"),
            sign_in="aws sso login",
            install="https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html",
        ),
        Cloud(
            id="gcp",
            label="Google Cloud",
            example_region="europe-west9",
            who_am_i=("gcloud", "auth", "application-default", "print-access-token"),
            sign_in="gcloud auth application-default login",
            install="https://cloud.google.com/sdk/docs/install",
        ),
    )
}
