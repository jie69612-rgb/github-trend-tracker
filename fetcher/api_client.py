"""GitHub REST API v3 client with rate limit handling.

Key features:
1. Token-based auth = 5000 req/hr (vs 60 unauthenticated)
2. X-RateLimit-Remaining header tracking
3. Exponential backoff on 403/429
4. Conditional requests (ETag/If-None-Match) saves quota
5. Graceful degradation
"""
import time, requests
from loguru import logger
from config import GITHUB_TOKEN, API_BASE, REQUEST_TIMEOUT, USER_AGENT, MAX_RETRIES, BASE_BACKOFF

class GitHubClient:
    def __init__(self, token: str = ""):
        self.token = token or GITHUB_TOKEN
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/vnd.github.v3+json"})
        if self.token: self.session.headers["Authorization"] = f"token {self.token}"
        self._etags = {}
        self._rate_remaining = None
        self._rate_reset = None

    def get_repo(self, full_name: str) -> dict | None:
        return self._request(f"{API_BASE}/repos/{full_name}")

    def get_repo_stats(self, full_name: str) -> dict | None:
        repo = self.get_repo(full_name)
        if not repo: return None
        return {"full_name": repo.get("full_name"), "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0), "open_issues": repo.get("open_issues_count", 0),
                "watchers": repo.get("watchers_count", 0), "language": repo.get("language", "Unknown"),
                "description": repo.get("description", ""), "topics": repo.get("topics", []),
                "created_at": repo.get("created_at"), "updated_at": repo.get("updated_at"),
                "pushed_at": repo.get("pushed_at"),
                "license": repo.get("license", {}).get("spdx_id") if repo.get("license") else None,
                "default_branch": repo.get("default_branch"), "size_kb": repo.get("size", 0),
                "has_wiki": repo.get("has_wiki", False), "archived": repo.get("archived", False)}

    def check_rate_limit(self) -> dict:
        return self._request(f"{API_BASE}/rate_limit") or {}

    def _request(self, url: str, use_etag: bool = True) -> dict | None:
        headers = {}
        if use_etag and url in self._etags: headers["If-None-Match"] = self._etags[url]
        for attempt in range(MAX_RETRIES):
            try:
                resp = self.session.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
                self._rate_remaining = resp.headers.get("X-RateLimit-Remaining")
                self._rate_reset = resp.headers.get("X-RateLimit-Reset")
                if resp.status_code == 304:
                    logger.debug(f"304: {url}")
                    return {}
                if resp.status_code in (403, 429):
                    reset_time = int(resp.headers.get("X-RateLimit-Reset", 0))
                    wait = max(reset_time - time.time(), 0) + 1
                    logger.warning(f"Rate limited! Wait {wait:.0f}s (Remaining: {self._rate_remaining})")
                    if wait > 300: return None
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                if "ETag" in resp.headers: self._etags[url] = resp.headers["ETag"]
                return resp.json()
            except requests.RequestException as e:
                wait = BASE_BACKOFF ** attempt
                logger.warning(f"Fail (attempt {attempt+1}/{MAX_RETRIES}): {e}")
                time.sleep(wait)
        return None

    def get_rate_status(self) -> dict:
        from datetime import datetime
        return {"remaining": self._rate_remaining,
                "reset_time": datetime.fromtimestamp(int(self._rate_reset)).isoformat() if self._rate_reset else None,
                "authenticated": bool(self.token)}
