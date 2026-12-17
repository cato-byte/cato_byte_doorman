"""Put a web application behind a sign-in and a private network.

| Module | Role |
|---|---|
| `settings` | What the person chooses, for each cloud |
| `clouds` | Whether the person is signed in to a cloud |
| `project` | One application: its folder, its plan and its state |
| `explain` | Describes a Terraform plan in plain words |
| `verify` | Checks from the internet that the doors are closed |
| `server` | The local web interface |
| `__main__` | The command line |
"""

__version__ = "0.1.0"
