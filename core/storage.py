"""Persistence.

Streamlit Community Cloud wipes the local disk on every reboot / redeploy / wake-up,
so in production the data lives as one JSON file on a separate `data` branch of the
app's own GitHub repo (the app is deployed from `main`, so data commits never
trigger a redeploy). Locally, without secrets, it falls back to a JSON file on disk.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

import requests

from core.models import empty_db, merge


class StorageError(RuntimeError):
    pass


class LocalStorage:
    persistent_in_cloud = False
    label = "local file"

    def __init__(self, path: str | os.PathLike = "data/wishlists.json"):
        self.path = Path(path)

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return empty_db()
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, db: dict[str, Any], message: str = "update") -> dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)
        return db


class GitHubStorage:
    persistent_in_cloud = True
    label = "GitHub"
    API = "https://api.github.com"

    def __init__(self, token: str, repo: str, branch: str = "data",
                 path: str = "wishlists.json", session: requests.Session | None = None):
        self.repo, self.branch, self.path = repo, branch, path
        self.s = session or requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}",
                               "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"})
        self.sha: str | None = None
        self._branch_checked = False

    # --- helpers
    def _url(self, p: str) -> str:
        # No trailing slash: GitHub answers 404 to ".../repos/owner/name/".
        return f"{self.API}/repos/{self.repo}/{p}" if p else f"{self.API}/repos/{self.repo}"

    def _ensure_branch(self) -> None:
        if self._branch_checked:
            return
        r = self.s.get(self._url(f"branches/{self.branch}"), timeout=15)
        if r.status_code == 404:
            repo = self.s.get(self._url(""), timeout=15)
            if repo.status_code != 200:
                raise StorageError(f"Can't read repo {self.repo}: {repo.status_code} {repo.text[:200]}")
            default = repo.json()["default_branch"]
            head = self.s.get(self._url(f"git/ref/heads/{default}"), timeout=15)
            if head.status_code != 200:
                raise StorageError(f"Can't read branch {default}: {head.text[:200]}")
            sha = head.json()["object"]["sha"]
            c = self.s.post(self._url("git/refs"), json={"ref": f"refs/heads/{self.branch}", "sha": sha}, timeout=15)
            if c.status_code not in (201, 422):  # 422 = created meanwhile
                raise StorageError(f"Can't create data branch: {c.status_code} {c.text[:200]}")
        elif r.status_code != 200:
            raise StorageError(f"GitHub error {r.status_code}: {r.text[:200]}")
        self._branch_checked = True

    def _get(self) -> tuple[dict[str, Any], str | None]:
        self._ensure_branch()
        r = self.s.get(self._url(f"contents/{self.path}"), params={"ref": self.branch}, timeout=15)
        if r.status_code == 404:
            return empty_db(), None
        if r.status_code != 200:
            raise StorageError(f"GitHub error {r.status_code}: {r.text[:200]}")
        meta = r.json()
        if meta.get("content"):
            raw = base64.b64decode(meta["content"])
        else:  # > 1 MB files come without inline content
            raw = self.s.get(meta["download_url"], timeout=15).content
        return json.loads(raw.decode("utf-8")), meta["sha"]

    # --- API
    def load(self) -> dict[str, Any]:
        db, self.sha = self._get()
        return db

    def save(self, db: dict[str, Any], message: str = "update") -> dict[str, Any]:
        """Write db; on a concurrent-edit conflict, merge with remote and retry."""
        for _attempt in range(3):
            body = {
                "message": message[:120],
                "content": base64.b64encode(json.dumps(db, ensure_ascii=False, indent=1).encode()).decode(),
                "branch": self.branch,
            }
            if self.sha:
                body["sha"] = self.sha
            r = self.s.put(self._url(f"contents/{self.path}"), json=body, timeout=20)
            if r.status_code in (200, 201):
                self.sha = r.json()["content"]["sha"]
                return db
            if r.status_code in (409, 422):  # sha mismatch → someone else saved
                remote, self.sha = self._get()
                db = merge(db, remote)
                continue
            raise StorageError(f"GitHub save failed {r.status_code}: {r.text[:200]}")
        raise StorageError("GitHub save failed after retries (conflict).")


def storage_from_secrets(secrets: Any) -> LocalStorage | GitHubStorage:
    try:
        token = secrets.get("GITHUB_TOKEN")
        repo = secrets.get("GITHUB_REPO")
    except Exception:  # no secrets.toml at all
        token = repo = None
    if token and repo:
        return GitHubStorage(token, repo, secrets.get("DATA_BRANCH", "data"),
                             secrets.get("DATA_PATH", "wishlists.json"))
    return LocalStorage(os.environ.get("WISHLIST_DB", "data/wishlists.json"))
