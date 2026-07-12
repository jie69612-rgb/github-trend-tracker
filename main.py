"""GitHub Trending Tracker - Entry point."""
import sys, time, argparse
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from loguru import logger

LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
logger.remove()
logger.add(LOG_DIR / "tracker.log", rotation="5 MB", retention="7 days", level="INFO",
           format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}")
logger.add(sys.stdout, level="INFO", format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | {message}")

from config import DATABASE_PATH
from fetcher import TrendingScraper, GitHubClient
from models import Database

def cmd_fetch_trending(args):
    scraper = TrendingScraper()
    client = GitHubClient()
    db = Database(DATABASE_PATH)
    db.init_db()
    logger.info(f"Fetching trending repos (since={args.since})")
    results = scraper.fetch_all_languages(since=args.since)
    all_repos = {}
    for lang, repos in results.items():
        for repo in repos:
            all_repos[repo["full_name"]] = repo
    logger.info(f"共发现 {len(all_repos)} 个项目")
    new_count = 0
    api_limited = False
    for i, (full_name, td) in enumerate(all_repos.items()):
        logger.info(f"[{i+1}/{len(all_repos)}] {full_name}...")

        if api_limited:
            stats = {
                "full_name": full_name,
                "stars": td.get("stars_total", 0),
                "forks": td.get("forks_today", 0),
                "open_issues": 0,
                "language": td.get("language", "Unknown"),
                "description": td.get("description", ""),
                "topics": [],
            }
        else:
            stats = client.get_repo_stats(full_name)
            rate = client.get_rate_status()
            remaining = rate.get("remaining", "?")
            if remaining and int(remaining) < len(all_repos) - i:
                logger.warning(f"API quota low ({remaining} left). Switching to Trending data for remaining repos.")
                api_limited = True
            if not stats:
                stats = {
                    "full_name": full_name,
                    "stars": td.get("stars_total", 0),
                    "forks": td.get("forks_today", 0),
                    "open_issues": 0,
                    "language": td.get("language", "Unknown"),
                    "description": td.get("description", ""),
                    "topics": [],
                }

        if db.upsert_repo(stats):
            new_count += 1
            logger.info(f"★ 新项目: {full_name} ({stats['stars']} stars)")
        db.record_daily_stats(full_name, stats["stars"], stats["forks"], stats["open_issues"])
        time.sleep(0.3)
    logger.info(f"完成: 新增 {new_count} 个, 共计 {len(all_repos)} 个")

def cmd_update_stats(args):
    client = GitHubClient()
    db = Database(DATABASE_PATH)
    from models.database import Repo as RM
    session = db.get_session()
    try:
        repos = session.query(RM).all()
    finally:
        session.close()
    logger.info(f"更新 {len(repos)} 个项目数据")
    updated = 0
    for i, repo in enumerate(repos):
        logger.info(f"[{i+1}/{len(repos)}] {repo.full_name}...")
        stats = client.get_repo_stats(repo.full_name)
        if stats:
            db.upsert_repo(stats)
            db.record_daily_stats(repo.full_name, stats["stars"], stats["forks"], stats["open_issues"])
            updated += 1
        time.sleep(0.3)
    logger.info(f"已更新 {updated}/{len(repos)}")

def cmd_dashboard(args):
    import subprocess
    dp = Path(__file__).parent / "dashboard" / "app.py"
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(dp), "--server.port", str(args.port)])

def cmd_schedule(args):
    interval = args.interval * 3600
    logger.info(f"Schedule mode: every {args.interval}h")
    while True:
        logger.info("=" * 50)
        logger.info(f"Cycle: {datetime.now().isoformat()}")
        class FA: since = "daily"
        cmd_fetch_trending(FA())
        cmd_update_stats(FA())
        logger.info(f"Waiting {args.interval}h...")
        time.sleep(interval)

def main():
    parser = argparse.ArgumentParser(description="GitHub Trending Tracker")
    sub = parser.add_subparsers(dest="command")
    pf = sub.add_parser("fetch-trending")
    pf.add_argument("--since", default="daily", choices=["daily","weekly","monthly"])
    sub.add_parser("update-stats")
    pd = sub.add_parser("dashboard")
    pd.add_argument("--port", type=int, default=8503)
    ps = sub.add_parser("schedule")
    ps.add_argument("--interval", type=int, default=6)
    args = parser.parse_args()
    if args.command == "fetch-trending": cmd_fetch_trending(args)
    elif args.command == "update-stats": cmd_update_stats(args)
    elif args.command == "dashboard": cmd_dashboard(args)
    elif args.command == "schedule": cmd_schedule(args)
    else: parser.print_help()

if __name__ == "__main__":
    main()
