"""
GitHub Trending page scraper using BeautifulSoup.

Why HTML scraping + API combo:
- Trending page tells us which repos are HOT (discovery)
- API gives us detailed stats (enrichment)
- This demonstrates "hybrid collection" pattern
"""
import re, requests
from bs4 import BeautifulSoup
from loguru import logger
from config import TRENDING_URL, REQUEST_TIMEOUT, USER_AGENT, SINCE_OPTIONS

class TrendingScraper:
    HEADERS = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}

    def fetch_trending(self, language: str = "", since: str = "daily") -> list:
        if since not in SINCE_OPTIONS: since = "daily"
        url = f"{TRENDING_URL}/{language}?since={since}" if language else f"{TRENDING_URL}?since={since}"
        logger.info(f"Fetching trending: {url}")
        try:
            resp = requests.get(url, headers=self.HEADERS, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error(f"Trending page fetch failed: {e}")
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        repos = []
        for article in soup.find_all("article", class_="Box-row"):
            try:
                info = self._parse_article(article)
                if info: repos.append(info)
            except Exception as e:
                logger.debug(f"Parse failed: {e}")
        logger.info(f"Fetched {len(repos)} trending repos [{language or 'all'}/{since}]")
        return repos

    def _parse_article(self, article) -> dict | None:
        h2 = article.find("h2", class_=lambda c: c and "h3" in c)
        if not h2: return None
        link = h2.find("a")
        if not link: return None
        href = link.get("href", "").strip("/")
        parts = href.split("/")
        if len(parts) < 2: return None
        full_name = f"{parts[0]}/{parts[1]}"
        desc_el = article.find("p", class_=lambda c: c and "col-9" in c)
        description = desc_el.get_text(strip=True) if desc_el else ""
        lang_el = article.find("span", itemprop="programmingLanguage")
        language = lang_el.get_text(strip=True) if lang_el else "Unknown"
        stars_total, stars_today, forks_today = 0, 0, 0
        for alink in article.find_all("a", class_=lambda c: c and "Link" in (c or "")):
            text = alink.get_text(strip=True)
            nums = re.findall(r"[\d,]+", text)
            if not nums: continue
            n = int(nums[0].replace(",", ""))
            if "star" in text.lower(): stars_total = n
            elif "fork" in text.lower(): forks_today = n
        for span in article.find_all("span", class_=lambda c: c and "float" in str(c or "")):
            nums = re.findall(r"[\d,]+", span.get_text(strip=True))
            if nums: stars_today = int(nums[0].replace(",", ""))
        return {"full_name": full_name, "description": description, "language": language, "stars_total": stars_total, "stars_today": stars_today, "forks_today": forks_today}

    def fetch_all_languages(self, since: str = "daily") -> dict:
        from config import TRACKED_LANGUAGES
        results = {"all": self.fetch_trending("", since)}
        for lang in TRACKED_LANGUAGES:
            results[lang] = self.fetch_trending(lang, since)
        return results
