# cato_byte_doorman

Put a web application behind a **sign-in** and a **private network**, on Azure, AWS or Google Cloud.

You have a container and a database. Doorman writes the Terraform that deploys them so that only one
door is open, and only the people you choose can pass it. Then it tries the doors from the internet.

![The plan, explained](docs/images/plan.png)

```mermaid
flowchart LR
    person([Person]) -->|cookie| gateway
    gateway[Sign-in gateway] <-->|who is it?| identity[Entra ID or Cognito]
    subgraph private[Private network]
        app[Your application] --> database[(PostgreSQL)]
    end
    gateway -->|token with the role| app
    stranger([Stranger]) -. refused .-> gateway
```

> **Status:** the gateway is tested with a real identity provider, and the Terraform modules with
> `terraform test`. They have not been deployed on a real cloud account yet: see
> [issue 8](https://github.com/cato-byte/cato_byte_doorman/issues/8). Read the plan before you apply it.

## Try the gateway on your computer

No cloud account needed, only [Docker](https://docs.docker.com/get-docker/):

```sh
git clone https://github.com/cato-byte/cato_byte_doorman && cd cato_byte_doorman
docker compose -f demo/compose.yaml up --build
```

Open <http://localhost:8000> and sign in as `ada`, with the password `ada`. The page shows what the
application receives. The `Authorization` header is there, but your browser never had it.

## Protect your application

You need Python 3.11, [Terraform](https://developer.hashicorp.com/terraform/install) 1.11 and the
command of your cloud (`az`, `aws` or `gcloud`).

1. Download the `.whl` file of the [latest release](https://github.com/cato-byte/cato_byte_doorman/releases).
2. Install and start it:

   ```sh
   pipx install ./cato_byte_doorman-*.whl
   doorman
   ```

3. Follow the five steps:

   | Step | What happens |
   |---|---|
   | **Describe** | You choose a cloud, a container image and who can enter |
   | **Read** | You see the Terraform files. Nothing exists yet |
   | **Plan and apply** | You see what will change, in plain words, then confirm |
   | **Check** | Your computer tries to enter as a stranger |
   | **Remove** | You see what will be deleted, then confirm |

**Doorman never asks for a password or a secret key.** You sign in with your cloud's own command, such
as `az login`. It runs on your computer, and sends nothing anywhere except to your cloud.

The same steps work [from a terminal](docs/settings.md).

## What each cloud uses

| | Azure | AWS | Google Cloud |
|---|---|---|---|
| Sign-in | Entra ID | Cognito | Identity-Aware Proxy |
| Gateway | ours | ours | Google's |
| Roles | administrator, reader | administrator, reader | one list of people |
| Containers | Container Apps | ECS Fargate | Cloud Run |
| Public address | the gateway | CloudFront | the proxy |
| Database | PostgreSQL, private endpoint | RDS PostgreSQL, private subnets | Cloud SQL, private address |
| Database access | managed identity, no password | password in Secrets Manager | password in Secret Manager |

Each cloud has its own Terraform files, because each one does this in its own way. Nothing is shared
for the sake of sharing.

## Documentation

- [How it works, and what it does not protect](docs/how_it_works.md)
- [Settings and command line](docs/settings.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
