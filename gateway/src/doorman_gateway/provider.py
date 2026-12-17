"""The identity provider, such as Entra ID or Cognito. It speaks OpenID Connect."""

import asyncio
import base64
import hashlib
from urllib.parse import urlencode

import httpx
import jwt

ALGORITHMS = ["RS256", "ES256"]
AZURE_SCOPE = "api://AzureADTokenExchange/.default"
ASSERTION_TYPE = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"


class SignInError(Exception):
    """The identity provider refused, or its reply cannot be trusted."""


class Provider:
    def __init__(self, config, client):
        self.config = config
        self.client = client
        self.description = None
        self.azure_identity = None

    async def describe(self):
        """Read the addresses of the provider, the first time only."""
        if self.description is None:
            address = f"{self.config.issuer.rstrip('/')}/.well-known/openid-configuration"
            response = (await self.client.get(address)).raise_for_status()
            description = response.json()
            if description["issuer"] != self.config.issuer:
                raise SignInError("The identity provider has another name than expected.")
            self.keys = jwt.PyJWKClient(description["jwks_uri"])
            self.description = description
        return self.description

    async def sign_in_url(self, callback, state, nonce, verifier):
        """Return the address where the person signs in.

        `state` links the answer to this browser, `nonce` links the token to this attempt, and the
        verifier (PKCE) makes a stolen code useless.
        """
        digest = hashlib.sha256(verifier.encode()).digest()
        parameters = {
            "response_type": "code",
            "client_id": self.config.client_id,
            "redirect_uri": callback,
            "scope": self.config.scopes,
            "state": state,
            "nonce": nonce,
            "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
            "code_challenge_method": "S256",
        }
        return f"{(await self.describe())['authorization_endpoint']}?{urlencode(parameters)}"

    async def exchange_code(self, code, callback, nonce, verifier):
        """Turn the code that the browser brought back into tokens."""
        tokens = await self.ask_tokens(
            grant_type="authorization_code",
            code=code,
            redirect_uri=callback,
            code_verifier=verifier,
        )
        await self.check_id_token(tokens.get("id_token"), nonce)
        return tokens

    async def renew(self, tokens):
        """Return new tokens, or None if the person must sign in again."""
        if "refresh_token" not in tokens:
            return None
        try:
            renewed = await self.ask_tokens(
                grant_type="refresh_token", refresh_token=tokens["refresh_token"]
            )
        except SignInError:
            return None
        return tokens | renewed  # some providers do not send every token again

    async def ask_tokens(self, **parameters):
        address = (await self.describe())["token_endpoint"]
        form = parameters | {"client_id": self.config.client_id} | await self.prove_identity()
        try:
            response = await self.client.post(address, data=form)
        except httpx.TransportError as error:
            raise SignInError("The identity provider does not answer.") from error
        if response.status_code != 200:
            raise SignInError("The identity provider refused the request.")
        return response.json()

    async def prove_identity(self):
        """Prove that the request comes from this gateway."""
        if self.config.client_secret:
            return {"client_secret": self.config.client_secret.get_secret_value()}
        return {
            "client_assertion_type": ASSERTION_TYPE,
            "client_assertion": await asyncio.to_thread(self.ask_azure_identity),
        }

    def ask_azure_identity(self):
        """Azure signs a short-lived proof for our managed identity: there is no secret to steal."""
        from azure.identity import DefaultAzureCredential

        self.azure_identity = self.azure_identity or DefaultAzureCredential()
        return self.azure_identity.get_token(AZURE_SCOPE).token

    async def check_id_token(self, token, nonce):
        try:
            key = await asyncio.to_thread(self.keys.get_signing_key_from_jwt, token)
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                issuer=self.config.issuer,
                audience=self.config.client_id,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as error:
            raise SignInError("The identity token is not valid.") from error
        if claims.get("nonce") != nonce:
            raise SignInError("The identity token belongs to another sign-in.")

    async def sign_out_url(self, tokens):
        """Return the address that also signs the person out of the provider, if there is one."""
        address = (await self.describe()).get("end_session_endpoint")
        if not address:
            return "/"
        parameters = {
            "client_id": self.config.client_id,
            "post_logout_redirect_uri": f"{self.config.public_url}/",
            "logout_uri": f"{self.config.public_url}/",  # the name that Cognito expects
        }
        if "id_token" in tokens:
            parameters["id_token_hint"] = tokens["id_token"]
        return f"{address}?{urlencode(parameters)}"
