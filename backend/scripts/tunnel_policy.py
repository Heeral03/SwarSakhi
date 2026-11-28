"""Create the ngrok password file for `make tunnel` (once) and show the phone login.

The file is .phone/policy.yml at the repo root. It is git-ignored.
"""

import os
import re
import secrets
from pathlib import Path

POLICY = Path(__file__).resolve().parents[2] / ".phone" / "policy.yml"
USER = "asha"

TEMPLATE = """on_http_request:
  - actions:
      - type: basic-auth
        config:
          credentials:
            - "{user}:{password}"
"""


def main() -> None:
    if not POLICY.exists():
        POLICY.parent.mkdir(exist_ok=True)
        # Created readable by the owner only.
        handle = os.open(POLICY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w") as file:
            file.write(TEMPLATE.format(user=USER, password=secrets.token_hex(6)))
    password = re.search(rf'"{USER}:([^"]+)"', POLICY.read_text()).group(1)
    print(f"Phone login  ->  username: {USER}   password: {password}")


if __name__ == "__main__":
    main()
