# Settings and command line

![The first step](images/describe.png)

The interface and the terminal use the same settings.

```sh
doorman save search.json     # writes the Terraform files
doorman plan search          # explains what will change
doorman apply search         # asks for the name, then makes the changes
doorman verify search        # tries the doors; fails if one is open
doorman plan search --remove # explains what will be deleted; `apply` then deletes it
```

Example for [cato_rag](https://github.com/cato-byte/cato_rag) on Azure:

```json
{
  "cloud": "azure",
  "name": "search",
  "region": "westeurope",
  "subscription_id": "00000000-0000-0000-0000-000000000000",
  "image": "ghcr.io/cato-byte/cato_rag:v0.2.0",
  "port": 8080,
  "memory": 2,
  "administrators": ["ada@example.com"],
  "readers": ["bob@example.com"],
  "environment": {
    "CATO_RAG_DATABASE_URL": "postgresql://{database_user}@{database_host}:5432/{database_name}?sslmode=require",
    "CATO_RAG_DATABASE_IDENTITY": "azure",
    "CATO_RAG_OIDC_ISSUER": "{issuer}",
    "CATO_RAG_OIDC_AUDIENCE": "{audience}"
  }
}
```

| Setting | Clouds | Meaning |
|---|---|---|
| `name` | all | 3 to 20 characters. Every resource starts with it |
| `region` | all | Such as `westeurope`, `eu-west-3` or `europe-west9` |
| `image` | all | Container image that the cloud can download without signing in |
| `port` | all | Where the application listens |
| `memory` | all | 1, 2 or 4 GB |
| `environment` | all | Variables of the application |
| `administrators`, `readers` | Azure, AWS | Accounts, by role |
| `people` | Google Cloud | Accounts that can enter |
| `subscription_id` | Azure | Who pays |
| `project` | Google Cloud | Who pays |
| `password_variable` | AWS, Google Cloud | Variable that receives the database password |

In `environment`, Doorman replaces these words:

| Word | Value |
|---|---|
| `{database_host}`, `{database_name}`, `{database_user}` | How to reach the database, on port 5432 |
| `{issuer}` | Who signs the tokens |
| `{audience}` | The name of your application in the tokens |

Never write a secret in `environment`: it would appear in the Terraform state.

## What your application must do

- Listen on `0.0.0.0`, on the chosen port, over HTTP.
- Read the token from `Authorization: Bearer ...` and check it. The role is in the claim `roles` on
  Azure, and `cognito:groups` on AWS.
- On Azure, ask its managed identity for a token and use it as the database password.
  [cato_rag does it](https://github.com/cato-byte/cato_rag/blob/main/src/cato_rag/service/database.py)
  in a few lines.
- To offer a sign-out, send a form: `<form method="post" action="/_doorman/sign-out">`.

## Update or go back

Change `image`, then plan and apply. If the new container does not start, Azure and Google Cloud keep
the previous version and AWS goes back to it. To go back later, write the previous image and apply.
