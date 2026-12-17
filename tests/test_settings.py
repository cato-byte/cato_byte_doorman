import re
from pathlib import Path

import pytest
from pydantic import ValidationError

import cato_byte_doorman
from cato_byte_doorman.explain import OTHER, find_topic
from cato_byte_doorman.settings import example, read_settings

from .conftest import AZURE

MODULES = Path(cato_byte_doorman.__file__).parent / "terraform"
AWS = {key: value for key, value in AZURE.items() if key != "subscription_id"} | {"cloud": "aws"}
GCP = {
    "cloud": "gcp",
    "name": "search",
    "region": "europe-west9",
    "project": "my-project",
    "image": "example.com/search:1",
    "port": 8080,
    "people": ["ada@example.com"],
}


@pytest.mark.parametrize("settings", [AZURE, AWS, GCP], ids=["azure", "aws", "gcp"])
def test_settings_match_the_variables_of_the_module(settings):
    text = (MODULES / settings["cloud"] / "variables.tf").read_text()
    variables = set(re.findall(r'^variable "(\w+)"', text, re.MULTILINE))
    assert read_settings(settings).to_terraform().keys() == variables


@pytest.mark.parametrize(
    "change",
    [
        {"name": "../../etc"},
        {"name": "Search"},
        {"port": 0},
        {"image": "-v /:/host"},
        {"administrators": []},
        {"administrators": ["not an address"]},
        {"environment": {"A B": "1"}},
        {"secret_key": "never"},
    ],
)
def test_refuses_wrong_settings(change):
    with pytest.raises(ValidationError):
        read_settings(AZURE | change)


@pytest.mark.parametrize("settings", [AZURE, AWS], ids=["azure", "aws"])
def test_the_example_is_valid(settings):
    read_settings(settings | example(settings["cloud"]))


def test_every_resource_of_the_modules_has_an_explanation():
    for module in MODULES.glob("*/*.tf"):
        for kind in re.findall(r'^resource "(\w+)"', module.read_text(), re.MULTILINE):
            assert find_topic(kind) != OTHER, kind
