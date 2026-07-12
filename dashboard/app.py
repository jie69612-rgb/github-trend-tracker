# -*- coding: utf-8 -*-
import sys, os
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).parent.parent)
sys.path.insert(0, PROJECT_ROOT)
os.chdir(PROJECT_ROOT)

import pandas as pd
import streamlit as st
import plotly.express as px
from datetime import date, timedelta

from models.database import Database, Repo, DailyStats
from config import DATABASE_PATH

st.set_page_config(page_title="GitHub 趋势追踪", layout="wide")
db = Database(DATABASE_PATH)

def page_hot():
    st.header("当前热门项目")
    session = db.get_session()
    try:
        repos = session.query(Repo).order_by(Repo.trending_count.desc(), Repo.stars.desc()).limit(50).all()
        if not repos:
            st.warning("还没有数据，请先运行: python main.py fetch-trending")
            return
        data = []
        for r in repos:
            url = f"https://github.com/{r.full_name}"
            data.append({
                "项目": r.full_name, "链接": url, "语言": r.language or "-",
                "Star": r.stars, "Fork": r.forks,
                "上榜次数": r.trending_count,
                "描述": (r.description or "")[:60]
            })
        df = pd.DataFrame(data)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("追踪项目", len(repos))
        c2.metric("平均Star", f"{int(df['Star'].mean()):,}")
        c3.metric("热门语言", df["语言"].value_counts().index[0])
        c4.metric("语言种类", df["语言"].nunique())

        col1, col2 = st.columns([1, 2])
        with col1:
            st.subheader("语言分布")
            lc = df["语言"].value_counts().reset_index()
            lc.columns = ["语言", "数量"]
            fig = px.pie(lc, names="语言", values="数量", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            st.subheader("热门项目排行")
            st.dataframe(
                df[["项目","链接","语言","Star","Fork","上榜次数","描述"]],
                use_container_width=True, hide_index=True,
                column_config={
                    "链接": st.column_config.LinkColumn("GitHub", display_text="打开"),
                }
            )
    finally:
        session.close()

def page_growth():
    st.header("Star 增长趋势")
    session = db.get_session()
    try:
        cutoff = date.today() - timedelta(days=30)
        stats = session.query(DailyStats).filter(
            DailyStats.stat_date >= cutoff
        ).order_by(DailyStats.stat_date).all()

        if not stats:
            st.warning("需要至少 2 天的数据，请再多运行几次 fetch-trending + update-stats")
            return

        sdata = []
        for s in stats:
            sdata.append({"项目": s.full_name, "日期": s.stat_date, "日增长": s.star_gain})
        sdf = pd.DataFrame(sdata)

        top10 = sdf.groupby("项目")["日增长"].mean().nlargest(10).index.tolist()
        sel = st.multiselect("选择要对比的项目", sorted(sdf["项目"].unique()), default=top10[:5])

        if sel:
            pdf = sdf[sdf["项目"].isin(sel)]
            fig = px.line(pdf, x="日期", y="日增长", color="项目", markers=True,
                         title="每日 Star 增量对比")
            st.plotly_chart(fig, use_container_width=True)

            pv = pdf.pivot_table(index="项目", values="日增长",
                                aggfunc=["mean","max","sum"]).round(1)
            pv.columns = ["平均日增", "最大日增", "总增长"]
            st.dataframe(pv.sort_values("平均日增", ascending=False),
                        use_container_width=True)
    finally:
        session.close()

def page_lang():
    st.header("语言趋势分析")
    session = db.get_session()
    try:
        repos = session.query(Repo).all()
        if not repos:
            st.warning("还没有数据")
            return

        ldata = []
        for r in repos:
            ldata.append({"语言": r.language or "其他", "Star": r.stars})
        ldf = pd.DataFrame(ldata)

        ls = ldf.groupby("语言").agg(
            项目数=("Star","count"),
            Star总数=("Star","sum"),
            平均Star=("Star","mean")
        ).sort_values("Star总数", ascending=False).head(15).reset_index()

        fig = px.bar(ls, x="语言", y="Star总数", color="平均Star", text="项目数",
                    title="各语言 Star 总量排名 (标签=项目数)")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(ls.round(0), use_container_width=True, hide_index=True)
    finally:
        session.close()

def page_rank():
    st.header("增长排行榜")
    avg_gains = db.get_trending_stats(days=7)
    if not avg_gains:
        st.warning("需要更多数据才能生成排行")
        return

    df = pd.DataFrame(avg_gains)
    t10 = df.head(10)
    st.subheader("Top 10 - 近7天平均每日Star增量")
    fig = px.bar(t10, x="full_name", y="avg_daily_gain", color="avg_daily_gain",
                text="avg_daily_gain", title="平均每日获得 Star 数")
    fig.update_traces(texttemplate="%{text:.0f}", textposition="outside")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(df, use_container_width=True, hide_index=True)

# ---- SIDEBAR ----
st.sidebar.title("GitHub 趋势追踪")
st.sidebar.caption("追踪开源项目增长")

page = st.sidebar.radio("导航", ["当前热门", "Star增长", "语言趋势", "增长排行"])

if page == "当前热门":
    page_hot()
elif page == "Star增长":
    page_growth()
elif page == "语言趋势":
    page_lang()
elif page == "增长排行":
    page_rank()
