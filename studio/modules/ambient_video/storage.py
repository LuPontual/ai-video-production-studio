"""Stage 11 — private, persistent storage. Write-once: an existing key is never overwritten or deleted.

Backends:
- `local:<dir>` — a directory (tests; a self-hosted machine).
- `rclone:<remote>:<path>` — any rclone remote (Google Drive, S3, R2…) configured from a secret on the runner.
  Uses `rclone copyto --immutable`, which refuses to modify an existing object. Requires the user to connect the
  account (approval gate 5) and is never selected by default.
Nothing here makes anything public: no sharing links are created.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .ledger import sha256_file


class StoreError(RuntimeError):
    pass


class LocalStore:
    kind = "local"

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _p(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise StoreError(f"key escapes store root: {key}")
        return p

    def exists(self, key: str) -> bool:
        return self._p(key).exists()

    def put(self, src: str | Path, key: str) -> dict:
        dst = self._p(key)
        digest = sha256_file(src)
        if dst.exists():
            if sha256_file(dst) == digest:
                return {"key": key, "sha256": digest, "status": "already_stored"}
            raise StoreError(f"write-once violation: {key} exists with different content")
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".partial")
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
        return {"key": key, "sha256": digest, "status": "stored", "bytes": dst.stat().st_size}

    def get(self, key: str, dst: str | Path) -> Path:
        shutil.copyfile(self._p(key), dst)
        return Path(dst)

    def path(self, key: str) -> Path:
        return self._p(key)


class RcloneStore:
    kind = "rclone"

    def __init__(self, remote: str):
        if os.environ.get("STORE_RCLONE_ENABLED") != "1":
            raise StoreError("rclone store disabled: set STORE_RCLONE_ENABLED=1 only after the account connection is approved")
        if not shutil.which("rclone"):
            raise StoreError("rclone not installed on this runner")
        self.remote = remote.rstrip("/")

    def _run(self, *args) -> subprocess.CompletedProcess:
        return subprocess.run(["rclone", *args], capture_output=True, text=True)

    def exists(self, key: str) -> bool:
        return self._run("lsf", f"{self.remote}/{key}").returncode == 0 and bool(self._run("lsf", f"{self.remote}/{key}").stdout.strip())

    def put(self, src: str | Path, key: str) -> dict:
        digest = sha256_file(src)
        p = self._run("copyto", "--immutable", "--checksum", str(src), f"{self.remote}/{key}")
        if p.returncode != 0:
            raise StoreError(f"rclone copyto failed: {p.stderr[-800:]}")
        return {"key": key, "sha256": digest, "status": "stored", "bytes": Path(src).stat().st_size}

    def get(self, key: str, dst: str | Path) -> Path:
        p = self._run("copyto", f"{self.remote}/{key}", str(dst))
        if p.returncode != 0:
            raise StoreError(f"rclone get failed: {p.stderr[-800:]}")
        return Path(dst)


def open_store(spec: str):
    if spec.startswith("local:"):
        return LocalStore(spec[len("local:"):])
    if spec.startswith("rclone:"):
        return RcloneStore(spec[len("rclone:"):])
    raise StoreError(f"unknown store spec {spec!r} (use local:<dir> or rclone:<remote>:<path>)")
