import re
from urllib.parse import urlsplit

import httpx

OWNER_NAME = re.compile(r"[\w-]+/[\w.-]+")
NOT_OWNERS = {"topics", "collections", "features", "sponsors", "orgs", "marketplace", "apps"}


class NotFound(Exception):
    pass


def repo_of(kind: str, name: str, url: str | None) -> str | None:
    parts = urlsplit(url if url and "://" in url else f"https://{url or ''}")
    if parts.hostname in ("github.com", "www.github.com"):
        path = parts.path.strip("/").split("/")
        if len(path) >= 2 and path[0] not in NOT_OWNERS:
            return f"{path[0]}/{path[1].removesuffix('.git')}"
        return None
    if parts.hostname:
        return None
    if kind == "repo" and OWNER_NAME.fullmatch(name):
        return name
    return None


def details(repo: str) -> dict | None:
    try:
        response = httpx.get(
            f"https://api.github.com/repos/{repo}", timeout=20, follow_redirects=True
        )
    except httpx.HTTPError:
        return None
    if response.status_code == 404:
        raise NotFound(repo)
    if response.status_code != 200:
        return None
    data = response.json()
    return {
        "stars": data.get("stargazers_count"),
        "last_commit": data.get("pushed_at"),
        "license": (data.get("license") or {}).get("spdx_id"),
    }
