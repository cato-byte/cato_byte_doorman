import pytest

from cato_byte_doorman import project

AZURE = {
    "cloud": "azure",
    "name": "search",
    "region": "westeurope",
    "subscription_id": "00000000-0000-0000-0000-000000000000",
    "image": "example.com/search:1",
    "port": 8080,
    "administrators": ["ada@example.com"],
}

# A small module that needs no cloud: `terraform_data` is part of Terraform itself.
SMALL_MODULE = """
resource "terraform_data" "app" {
  input = "https://app.test"
}
output "url" { value = terraform_data.app.output }
output "sign_in_host" { value = "identity.test" }
output "private_addresses" { value = {} }
"""


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    """Keep the tests away from your own applications."""
    monkeypatch.setattr(project, "FOLDER", tmp_path)
    return tmp_path


@pytest.fixture
def small_project(folder):
    """An application whose Terraform files are replaced by the small module."""
    from cato_byte_doorman.settings import read_settings

    saved = project.Project.save(read_settings(AZURE))
    for file in saved.folder.glob("*.tf*"):
        file.unlink()
    (saved.folder / "main.tf").write_text(SMALL_MODULE)
    return saved
