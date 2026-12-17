# How it works

## The problem

A web page that handles its own sign-in must keep a token in the browser. Any script that runs in the
page can steal it: a bad dependency is enough. And a database with a public address is one leaked
password away from a theft.

## The gateway

Doorman puts a small server, the gateway, in front of your application. This pattern is called
*Backend-for-Frontend* (BFF).

1. Ada opens the page. She has no session, so the gateway sends her to the identity provider.
2. She signs in there. The gateway never sees her password.
3. The provider sends her back with a code that works once. The gateway exchanges it for tokens.
4. The gateway keeps the tokens, and gives the browser a cookie with a random number.
5. For each request, the gateway finds the session and adds the token. The application checks the token,
   and reads Ada's role in it.

| Threat | Protection |
|---|---|
| A script in the page steals the session | The cookie is `HttpOnly`, and no token reaches the browser |
| Somebody steals the code of step 3 | PKCE: only the server that started can use it |
| An attacker makes Ada sign in to *their* account | `state` and `nonce` link the answer to her browser |
| Another website sends a change with Ada's cookie | `Sec-Fetch-Site` and `Origin` are checked, and the cookie is `SameSite` |
| A visitor invents an identity header | The gateway removes it before it forwards the request |
| Somebody pretends to be the gateway | It proves who it is: managed identity on Azure, secret on AWS |

**Your application must still check the token**: its signature, issuer, audience and expiry. The network
then protects you even if one check is wrong, and the check protects you even if the network is wrong.

### On Azure, without any secret

Usually a gateway has a secret to talk to Entra ID. Secrets leak and expire. Here, Azure signs a
short-lived proof for the gateway's *managed identity*, and Entra ID accepts it (*workload identity
federation*). The application opens the database in the same way. There is no password to steal.

### On Google Cloud

Google already sells a doorman: Identity-Aware Proxy. Using it means less code to maintain, so there is
no gateway in this module. The application receives the identity in the header
`X-Goog-IAP-JWT-Assertion`, without a role. An application that only reads `Authorization` needs a small
change. Your project must belong to a Google Cloud organization.

## The private network

Only the front door has a public address. Each part accepts only the one before it:

`internet → front door → gateway → application → database`

## Choices and their price

**Sessions in memory.** The gateway needs no database. But a restart signs people out (the identity
provider usually signs them in again at once), and there can only be one gateway for each application.

**One plan, then exactly that plan.** Doorman saves the plan that you read, and Terraform refuses it if
the cloud has changed since.

**The state stays on your computer**, in `~/.cato-byte-doorman`. It is simple, but a team needs a shared
state: copy the files and add a [backend](https://developer.hashicorp.com/terraform/language/backend).
On AWS, the state contains the gateway's secret, so the folder is only readable by you.

**Destroy deletes the data**, without a last backup. Doorman warns you, and asks for the name.

## What it does not do

- It does not protect an application from its own faults, such as an SQL injection.
- It does not stop a person who has access from copying data.
- It adds no protection against massive attacks beyond what each cloud gives by default.
- It does not support WebSockets.
- It does not back up your data elsewhere.

## Costs

Your cloud charges you while the application exists, even if nobody uses it: the database, two
containers that never stop and, on AWS, a NAT gateway and a load balancer. Check the price calculator
of your cloud first, and use **Remove** after a test.
