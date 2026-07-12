"""SQLite + SQLAlchemy models for GitHub trend tracking."""
import os
from datetime import datetime, date
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Index, UniqueConstraint
from sqlalchemy.orm import sessionmaker, declarative_base
from loguru import logger
Base = declarative_base()

class Repo(Base):
    __tablename__ = "repos"
    id = Column(Integer, primary_key=True, autoincrement=True)
    full_name = Column(String(200), nullable=False, unique=True)
    description = Column(String(1000))
    language = Column(String(50))
    topics = Column(String(500))
    license_type = Column(String(100))
    stars = Column(Integer, default=0)
    forks = Column(Integer, default=0)
    open_issues = Column(Integer, default=0)
    watchers = Column(Integer, default=0)
    size_kb = Column(Integer, default=0)
    created_at = Column(DateTime)
    pushed_at = Column(DateTime)
    archived = Column(Integer, default=0)
    first_seen = Column(DateTime, default=datetime.now)
    last_updated = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    trending_count = Column(Integer, default=0)
    __table_args__ = (Index("idx_full_name", "full_name"), Index("idx_language", "language"), Index("idx_stars", "stars"))

class DailyStats(Base):
    __tablename__ = "daily_stats"
    id = Column(Integer, primary_key=True, autoincrement=True)
    full_name = Column(String(200), nullable=False)
    stat_date = Column(Date, nullable=False)
    stars = Column(Integer, default=0)
    forks = Column(Integer, default=0)
    open_issues = Column(Integer, default=0)
    star_gain = Column(Integer, default=0)
    star_growth_rate = Column(Float, default=0.0)
    record_time = Column(DateTime, default=datetime.now)
    __table_args__ = (UniqueConstraint("full_name", "stat_date", name="uq_repo_date"), Index("idx_stat_date", "stat_date"), Index("idx_stat_repo", "full_name"))

class Database:
    def __init__(self, db_path="data/github_trends.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.engine = create_engine(f"sqlite:///{db_path}", echo=False)
        self.Session = sessionmaker(bind=self.engine)

    def init_db(self):
        Base.metadata.create_all(self.engine)
        logger.info("Database tables created")

    def get_session(self):
        return self.Session()

    @staticmethod
    def _parse_dt(val):
        if not val: return None
        try: return datetime.fromisoformat(val.replace("Z","+00:00").replace("T"," ").split("+")[0].split(".")[0])
        except: return None

    def upsert_repo(self, data: dict) -> bool:
        session = self.Session()
        try:
            existing = session.query(Repo).filter_by(full_name=data["full_name"]).first()
            if existing:
                existing.stars = data.get("stars", existing.stars)
                existing.forks = data.get("forks", existing.forks)
                existing.open_issues = data.get("open_issues", existing.open_issues)
                existing.watchers = data.get("watchers", existing.watchers)
                existing.last_updated = datetime.now()
                existing.trending_count = (existing.trending_count or 0) + 1
                session.commit()
                return False
            else:
                created = self._parse_dt(data.get("created_at"))
                pushed = self._parse_dt(data.get("pushed_at"))
                repo = Repo(
                    full_name=data["full_name"], description=data.get("description",""),
                    language=data.get("language"), topics=",".join(data.get("topics",[])),
                    license_type=data.get("license"), stars=data.get("stars",0),
                    forks=data.get("forks",0), open_issues=data.get("open_issues",0),
                    watchers=data.get("watchers",0), size_kb=data.get("size_kb",0),
                    created_at=created, pushed_at=pushed,
                    archived=1 if data.get("archived") else 0,
                    first_seen=datetime.now(), last_updated=datetime.now(), trending_count=1)
                session.add(repo)
                session.commit()
                return True
        except Exception as e:
            session.rollback()
            logger.error(f"Upsert failed for {data.get('full_name','?')}: {e}")
            return False
        finally:
            session.close()

    def record_daily_stats(self, full_name, stars, forks, open_issues):
        session = self.Session()
        try:
            today = date.today()
            existing = session.query(DailyStats).filter_by(full_name=full_name, stat_date=today).first()
            if existing:
                return False
            yesterday = (session.query(DailyStats)
                        .filter(DailyStats.full_name==full_name, DailyStats.stat_date<today)
                        .order_by(DailyStats.stat_date.desc()).first())
            star_gain = 0
            growth_rate = 0.0
            if yesterday:
                star_gain = stars - yesterday.stars
                if yesterday.stars > 0:
                    growth_rate = round(star_gain / yesterday.stars * 100, 2)
            session.add(DailyStats(
                full_name=full_name, stat_date=today, stars=stars,
                forks=forks, open_issues=open_issues,
                star_gain=star_gain, star_growth_rate=growth_rate,
                record_time=datetime.now()))
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            logger.error(f"Stats failed: {e}")
            return False
        finally:
            session.close()

    def get_trending_stats(self, days=7):
        from collections import defaultdict
        from datetime import timedelta
        session = self.Session()
        try:
            cutoff = date.today() - timedelta(days=days)
            results = (session.query(DailyStats.full_name, DailyStats.star_gain)
                      .filter(DailyStats.stat_date >= cutoff).all())
            rg = defaultdict(list)
            for n, g in results:
                rg[n].append(g)
            avg = [{"full_name": n, "avg_daily_gain": round(sum(g)/len(g),1), "days_tracked": len(g)}
                   for n, g in rg.items() if len(g) >= 2]
            avg.sort(key=lambda x: x["avg_daily_gain"], reverse=True)
            return avg
        finally:
            session.close()
