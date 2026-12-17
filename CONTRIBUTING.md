# Contributing

## Set up

```sh
git clone https://github.com/cato-byte/cato_byte_doorman && cd cato_byte_doorman
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" -e "gateway[dev]"
(cd web && npm install && npm run build)
doorman
```

## How the code is organised

| Folder | Role |
|---|---|
| `src/cato_byte_doorman/` | The tool. `__init__.py` lists its modules |
| `src/cato_byte_doorman/terraform/` | One independent Terraform module for each cloud |
| `web/` | The local interface, in React. `api.ts` contains every call |
| `gateway/` | The sign-in gateway, deployed next to the application. It does not depend on the tool |
| `demo/` | The gateway with Keycloak, on your computer |

To add a resource to a module, also add its type to a topic in `explain.py`. To add a variable, add it
to `settings.py`. Tests compare both with the Terraform files.

## Test

```sh
ruff check . && ruff format --check .
pytest            # the tool, with the real Terraform and no cloud
pytest gateway    # the gateway, with a fake identity provider
(cd web && npm test)
```

Each Terraform module has its tests. They need no account, but they download the provider, which is
large:

```sh
cd src/cato_byte_doorman/terraform/azure
terraform init -backend=false && terraform validate && terraform test
```

GitHub Actions runs everything, and signs in to the demo with Keycloak.

## Release

1. Change the version in `src/cato_byte_doorman/__init__.py` and `gateway/pyproject.toml`, and describe
   the changes in `CHANGELOG.md`.
2. Commit, then push a tag: `git tag v0.2.0 && git push origin main v0.2.0`

GitHub Actions tests everything, publishes the image of the gateway, then the release.
