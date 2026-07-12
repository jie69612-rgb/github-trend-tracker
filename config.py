"""
GitHub Trending Tracker - Configuration
"""
import os

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
API_BASE = "https://api.github.com"
TRENDING_URL = "https://github.com/trending"
DATABASE_PATH = os.path.join(os.path.dirname(__file__), "data", "github_trends.db")
TRACKED_LANGUAGES = ["python", "javascript", "go", "rust", "typescript", "java"]
SINCE_OPTIONS = ["daily", "weekly", "monthly"]
MAX_REPOS_PER_LANG = 10
REQUEST_TIMEOUT = 30
USER_AGENT = "GitHub-Trend-Tracker/1.0"
MAX_RETRIES = 3
BASE_BACKOFF = 2
