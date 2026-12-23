"""Read-only cloud book bootstrap. No storage secret or original PDF is served."""
import getpass
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

BASE = "https://iatzypiwpotmjjrpccrr.supabase.co"
BUCKET = "clinic-books"
BOOKS = {
    "ceo.pdf": "90f19d2032c2ff674b1fae6706b35e05a463c895c5c795af64ceb9a5c7f50aad",
    "diseases.pdf": "d432c14de810d4b1b4d30d76e7b8de28fec498066b3f1a808e41e181ed1293e8",
    "hygiene.pdf": "0a4498f6906d84e9fd0e00455759f0224f43ba7f52a3bd2f515078948ca5ac2c",
}
LIMIT = 10 * 1024 * 1024

class StorageError(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def _request(path, headers=None, body=None, limit=LIMIT):
    req = Request(BASE + path, data=body, headers=headers or {})
    try:
        with build_opener(NoRedirect()).open(req, timeout=20) as resp:
            data = resp.read(limit + 1)
            if len(data) > limit:
                raise StorageError("Cloud response exceeds size limit.")
            return data
    except HTTPError as exc:
        raise StorageError(f"Cloud request failed (HTTP {exc.code}).") from None
    except (OSError, URLError):
        raise StorageError("Cloud connection failed.") from None

def populate(folder, key, email, password, uid):
    """Create validated private local copies for the existing watermarked renderer."""
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", key):
        raise StorageError("Use the Supabase publishable key.")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", uid):
        raise StorageError("The restricted reader user UUID is required.")
    root = Path(folder)
    if root.is_symlink() or not root.is_dir() or any(root.iterdir()):
        raise StorageError("A fresh private cache directory is required.")
    root.chmod(0o700)
    # Stop startup if any expected PDF responds through the public URL.
    for name in BOOKS:
        try:
            _request(f"/storage/v1/object/public/{BUCKET}/{name}", limit=LIMIT)
        except StorageError as exc:
            if str(exc) not in {"Cloud request failed (HTTP 400).", "Cloud request failed (HTTP 401).",
                                "Cloud request failed (HTTP 403).", "Cloud request failed (HTTP 404)."}:
                raise
        else:
            raise StorageError("A book responds publicly. Make the bucket private.")
    try:
        token = json.loads(_request("/auth/v1/token?grant_type=password",
            {"apikey": key, "Content-Type": "application/json"},
            json.dumps({"email": email, "password": password}).encode(), limit=200_000))
        if token["user"]["id"].lower() != uid.lower() or not token["access_token"]:
            raise StorageError("Unexpected storage reader identity.")
        access = token["access_token"]
    except (KeyError, TypeError, ValueError):
        raise StorageError("Invalid restricted account sign-in response.") from None
    for name, expected in BOOKS.items():
        data = _request(f"/storage/v1/object/authenticated/{BUCKET}/{name}",
                        {"apikey": key, "Authorization": "Bearer " + access})
        if not data.startswith(b"%PDF-") or hashlib.sha256(data).hexdigest() != expected:
            raise StorageError(f"Book integrity check failed for {name}. Upload the original supplied PDF.")
        target = root / name
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(data)
        print(f"{name}: private access and file integrity verified", flush=True)
    return root

def main():
    if not sys.stdin.isatty():
        raise StorageError("Use an interactive terminal for this check.")
    print("Read-only cloud storage check. Files are fetched into a temporary private folder.")
    key = getpass.getpass("Supabase publishable key: ").strip()
    email = input("Dedicated storage reader email: ").strip()
    uid = input("Dedicated storage reader UUID: ").strip()
    password = getpass.getpass("Dedicated storage reader password: ")
    with tempfile.TemporaryDirectory(prefix="warda-check-") as folder:
        populate(folder, key, email, password, uid)
    print("PASS - three cloud eBooks verified. Temporary copies removed.")

if __name__ == "__main__":
    try:
        main()
    except (StorageError, EOFError, KeyboardInterrupt) as exc:
        sys.exit(str(exc) or "Cancelled.")
