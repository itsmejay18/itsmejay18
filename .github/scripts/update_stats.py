#!/usr/bin/env python3
"""Refresh the profile stats SVGs from the live GitHub account.

Counts commits, pull requests and issues authored in the last 12 months, plus
owned repositories and stars across all owned repositories (public + private).
Requires a token in STATS_TOKEN that can read the account's private repos.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://api.github.com"
USERNAME = os.environ.get("STATS_USERNAME", "itsmejay18")
TOKEN = os.environ.get("STATS_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parents[2]
SVG_FILES = [
    ROOT / "assets" / "stats-light.svg",
    ROOT / "assets" / "stats-dark.svg",
]

# Coordinates of the value text nodes in both SVG variants.
VALUE_NODES = [
    ("79", "124", "commits"),
    ("197", "244", "prs"),
    ("315", "284", "issues"),
    ("433", "244", "stars"),
    ("551", "244", "repos"),
]


def api_get(path: str, params: dict[str, str] | None = None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "itsmejay18-profile-stats",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API {exc.code} for {url}: {body[:500]}") from exc


def search_count(endpoint: str, query: str) -> int:
    data = api_get(endpoint, {"q": query, "per_page": "1"})
    return int(data["total_count"])


def fetch_counts() -> dict[str, int]:
    viewer = api_get("/user")
    login = viewer.get("login", "")
    if login.lower() != USERNAME.lower():
        raise RuntimeError(
            f"STATS_TOKEN belongs to '{login}', expected '{USERNAME}'. "
            "Use a token for the profile account."
        )

    repos: list[dict] = []
    page = 1
    while True:
        batch = api_get(
            "/user/repos",
            {
                "affiliation": "owner",
                "visibility": "all",
                "per_page": "100",
                "page": str(page),
                "sort": "full_name",
            },
        )
        repos.extend(repo for repo in batch if repo["owner"]["login"].lower() == USERNAME.lower())
        if len(batch) < 100:
            break
        page += 1
        if page > 100:
            raise RuntimeError("Repository pagination did not terminate")

    since = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%d")

    counts = {
        "commits": search_count(
            "/search/commits", f"author:{USERNAME} author-date:>={since}"
        ),
        "prs": search_count(
            "/search/issues", f"author:{USERNAME} type:pr created:>={since}"
        ),
        "issues": search_count(
            "/search/issues", f"author:{USERNAME} type:issue created:>={since}"
        ),
        "stars": sum(int(repo.get("stargazers_count", 0)) for repo in repos),
        "repos": len(repos),
    }

    private_repos = sum(1 for repo in repos if repo.get("private"))
    print(
        "Stats: "
        + ", ".join(f"{key}={value}" for key, value in counts.items())
        + f" (private repos visible: {private_repos}, window starts {since})"
    )
    if repos and private_repos == 0:
        print(
            "Warning: no private repositories were visible. Check that STATS_TOKEN "
            "has access to all repositories.",
            file=sys.stderr,
        )
    return counts


def update_svg(path: Path, counts: dict[str, int]) -> bool:
    original = path.read_text(encoding="utf-8")
    updated = original

    for x, y, key in VALUE_NODES:
        pattern = re.compile(rf'(<text x="{x}" y="{y}"[^>]*>)[^<]*(</text>)')
        updated, replacements = pattern.subn(
            lambda match, value=counts[key]: f"{match.group(1)}{value}{match.group(2)}",
            updated,
        )
        if replacements != 1:
            raise RuntimeError(
                f"{path}: expected one value node at ({x}, {y}), found {replacements}"
            )

    aria = (
        f'GitHub stats: Commits {counts["commits"]}, PRs {counts["prs"]}, '
        f'Issues {counts["issues"]}, Stars {counts["stars"]}, Repos {counts["repos"]}'
    )
    updated, replacements = re.subn(
        r'aria-label="GitHub stats: [^"]*"', f'aria-label="{aria}"', updated, count=1
    )
    if replacements != 1:
        raise RuntimeError(f"{path}: aria-label not found")

    if updated != original:
        path.write_text(updated, encoding="utf-8")
        return True
    return False


def main() -> int:
    if not TOKEN:
        print(
            "ERROR: STATS_TOKEN is not set. Create a fine-grained PAT for "
            f"{USERNAME} with read access to all repositories and add it as the "
            "repository secret STATS_TOKEN.",
            file=sys.stderr,
        )
        return 1

    counts = fetch_counts()
    changed = [path.name for path in SVG_FILES if update_svg(path, counts)]
    if changed:
        print("Updated: " + ", ".join(changed))
    else:
        print("Stats SVGs already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
