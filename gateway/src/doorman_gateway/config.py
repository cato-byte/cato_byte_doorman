"""Settings, read from environment variables that start with GATEWAY_."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GATEWAY_", env_ignore_empty=True)

    public_url: str  # the address that people open
    app_url: str  # the private address of the application

    issuer: str
    client_id: str
    scopes: str = "openid profile email"

    # How the gateway proves who it is: with a secret, or with its managed identity on Azure.
    client_secret: SecretStr | None = None
    client_identity: Literal["azure"] | None = None

    # The token that the application receives. Some providers only put the roles in the ID token.
    forwarded_token: Literal["access_token", "id_token"] = "access_token"
    session_hours: int = 8

    @field_validator("public_url")
    @classmethod
    def check_public_url(cls, value):
        """Browsers refuse our cookies without HTTPS, except on this computer."""
        url = urlsplit(value)
        if url.scheme != "https" and url.hostname != "localhost":
            raise ValueError("must start with https://")
        return f"{url.scheme}://{url.netloc}"

    @model_validator(mode="after")
    def check(self):
        if bool(self.client_secret) == bool(self.client_identity):
            raise ValueError("Set either GATEWAY_CLIENT_SECRET or GATEWAY_CLIENT_IDENTITY.")
        return self
