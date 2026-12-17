"""Start the gateway: python -m doorman_gateway"""

import os
import sys

import uvicorn
from pydantic import ValidationError

from .app import create_app
from .config import Config


def main():
    try:
        config = Config()
    except ValidationError as error:
        sys.exit("\n".join(f"{problem['loc']}: {problem['msg']}" for problem in error.errors()))
    uvicorn.run(
        create_app(config),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        server_header=False,
    )


if __name__ == "__main__":
    main()
