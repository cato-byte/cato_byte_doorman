"""What the person chooses. Each cloud has its own settings, as each Terraform module does."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from . import __version__

GATEWAY_IMAGE = f"ghcr.io/cato-byte/doorman-gateway:v{__version__}"

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{1,18}[a-z0-9]$")]
Region = Annotated[str, Field(pattern=r"^[a-z0-9-]+$")]
Image = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._/:@-]+$")]
Email = Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+$")]
VariableName = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")]


class Application(BaseModel):
    """What every cloud needs to know."""

    model_config = ConfigDict(extra="forbid")

    name: Name
    region: Region
    image: Image
    port: int = Field(ge=1, le=65535)
    memory: Literal[1, 2, 4] = 2
    environment: dict[VariableName, str] = {}

    def to_terraform(self):
        """Return the variables of the Terraform module."""
        return self.model_dump(exclude={"cloud"})


class WithRoles(Application):
    """Azure and AWS: our gateway signs people in, and gives them a role."""

    administrators: list[Email] = Field(min_length=1)
    readers: list[Email] = []

    def to_terraform(self):
        return super().to_terraform() | {"gateway_image": GATEWAY_IMAGE}


class AzureSettings(WithRoles):
    cloud: Literal["azure"] = "azure"
    subscription_id: str = Field(pattern=r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")


class AwsSettings(WithRoles):
    cloud: Literal["aws"] = "aws"
    password_variable: VariableName = "DATABASE_PASSWORD"


class GcpSettings(Application):
    """Google Cloud signs people in by itself, without roles."""

    cloud: Literal["gcp"] = "gcp"
    project: str = Field(pattern=r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
    password_variable: VariableName = "DATABASE_PASSWORD"
    people: list[Email] = Field(min_length=1)


Settings = Annotated[AzureSettings | AwsSettings | GcpSettings, Field(discriminator="cloud")]
read_settings = TypeAdapter(Settings).validate_python

# ---------- An application that is ready to use ----------

CATO_RAG = {
    "image": "ghcr.io/cato-byte/cato_rag:v0.2.0",
    "port": 8080,
    "memory": 2,
    "environment": {
        "CATO_RAG_DATABASE_URL": (
            "postgresql://{database_user}@{database_host}:5432/{database_name}?sslmode=require"
        ),
        "CATO_RAG_OIDC_ISSUER": "{issuer}",
        "CATO_RAG_OIDC_AUDIENCE": "{audience}",
    },
}


def example(cloud):
    """Return the settings of cato_rag on this cloud, or None if it cannot run there."""
    if cloud == "azure":
        identity = {"CATO_RAG_DATABASE_IDENTITY": "azure"}
        return CATO_RAG | {"environment": CATO_RAG["environment"] | identity}
    if cloud == "aws":
        roles = {"CATO_RAG_OIDC_ROLES_CLAIM": "cognito:groups"}
        return CATO_RAG | {
            "environment": CATO_RAG["environment"] | roles,
            "password_variable": "CATO_RAG_DATABASE_PASSWORD",
        }
    return None  # it cannot read the tokens of Google's proxy yet
