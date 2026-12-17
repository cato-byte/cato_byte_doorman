"""A sign-in gateway in front of a web application: the Backend-for-Frontend pattern.

| Module | Role |
|---|---|
| `app` | The routes: sign in, sign out, and everything else goes to the application |
| `provider` | Talks to the identity provider |
| `sessions` | Remembers who is signed in |
| `proxy` | Forwards a request to the application |
| `http` | Makes the HTTP clients |
| `config` | Settings |
"""
