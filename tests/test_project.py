import json

import pytest

from cato_byte_doorman.explain import explain
from cato_byte_doorman.project import Project, ProjectError
from cato_byte_doorman.settings import read_settings

from .conftest import AZURE


def ignore(line):
    pass


def test_saves_the_module_and_the_settings():
    project = Project.save(read_settings(AZURE))
    assert "containers.tf" in project.read_files()
    variables = json.loads((project.folder / "terraform.tfvars.json").read_text())
    assert variables["administrators"] == ["ada@example.com"]
    assert project.folder.stat().st_mode & 0o077 == 0
    assert Project.list_names() == ["search"]


@pytest.mark.parametrize("name", ["unknown", "..", "../..", ""])
def test_refuses_unknown_applications(name):
    with pytest.raises(ProjectError):
        Project.open(name)


def test_plans_applies_then_removes(small_project):
    with pytest.raises(ProjectError, match="Make a plan"):
        small_project.apply(ignore)

    assert small_project.plan(report=ignore)["create"] == 1
    assert not small_project.is_deployed()

    small_project.apply(ignore)
    assert small_project.is_deployed()
    assert small_project.read_outputs()["url"] == "https://app.test"
    with pytest.raises(ProjectError):  # a plan only works once
        small_project.apply(ignore)

    assert small_project.plan(remove=True, report=ignore)["delete"] == 1
    small_project.apply(ignore)
    assert not small_project.is_deployed()


def test_new_settings_cancel_the_plan(small_project):
    small_project.plan(report=ignore)
    Project.save(read_settings(AZURE | {"port": 9000}))
    with pytest.raises(ProjectError, match="Make a plan"):
        small_project.apply(ignore)


def test_a_deployed_application_stays_in_its_cloud(small_project):
    small_project.plan(report=ignore)
    small_project.apply(ignore)
    settings = {key: value for key, value in AZURE.items() if key != "subscription_id"}
    with pytest.raises(ProjectError, match="Remove this application"):
        Project.save(read_settings(settings | {"cloud": "aws"}))


def test_shows_why_terraform_stopped(small_project):
    (small_project.folder / "main.tf").write_text("nonsense")
    lines = []
    with pytest.raises(ProjectError):
        small_project.plan(report=lines.append)
    assert any("nonsense" in line for line in lines)


def make_change(kind, *actions):
    change = {"actions": list(actions)}
    return {"mode": "managed", "type": kind, "address": f"{kind}.app", "change": change}


def test_explains_a_plan():
    explanation = explain(
        {
            "resource_changes": [
                make_change("aws_vpc", "create"),
                make_change("aws_lb", "no-op"),
                make_change("aws_ecs_service", "update"),
                make_change("aws_db_instance", "delete", "create"),
            ]
        }
    )
    counts = [explanation[name] for name in ("create", "update", "delete")]
    assert counts == [2, 1, 1]
    titles = [topic["title"] for topic in explanation["topics"]]
    assert titles == ["Private network", "Containers", "Database"]
    assert "all its data will be deleted" in explanation["warnings"][0]
    assert len(explanation["warnings"]) == 2
