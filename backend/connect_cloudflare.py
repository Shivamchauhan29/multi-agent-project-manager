"""Connect the development account without running inference."""
import getpass
import os
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from dotenv import set_key

ENV = Path(__file__).resolve().with_name(".env")


def connect(account, token, client, path):
    if not re.fullmatch(r"[0-9a-fA-F]{32}", account) or not re.fullmatch(r"[A-Za-z0-9_.-]+", token):
        raise ValueError("Check the account ID and API token format.")
    result = client.get(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/models/search",
        headers={"Authorization": f"Bearer {token}"},
        params={"per_page": 1},
    )
    if result.status_code != 200:
        raise ValueError(f"Cloudflare returned HTTP {result.status_code}. Check account and token permissions.")
    data = result.json()
    if not isinstance(data, dict) or data.get("success") is not True:
        raise ValueError("Cloudflare did not confirm catalog access.")
    with TemporaryDirectory(dir=path.parent) as folder:
        pending = Path(folder) / ".env"
        pending.write_bytes(path.read_bytes() if path.exists() else b"")
        set_key(pending, "CLOUDFLARE_ACCOUNT_ID", account)
        set_key(pending, "CLOUDFLARE_API_TOKEN", token)
        pending.chmod(0o600)
        os.replace(pending, path)


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run in an interactive terminal.")
    account = input("Cloudflare Account ID: ").strip()
    token = getpass.getpass("Workers AI API token (hidden): ").strip()
    try:
        with httpx.Client(timeout=15, trust_env=False) as client:
            connect(account, token, client, ENV)
    except (httpx.HTTPError, OSError):
        raise SystemExit("Connection or file update failed. Check network and backend permissions.") from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("PASS Workers AI catalog access verified. Saved backend/.env. No inference requested.")


if __name__ == "__main__":
    main()
