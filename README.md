# GitHub 开源项目趋势追踪系统

通过 **GitHub Trending 页面爬取 + REST API 数据补充**，追踪开源项目的增长趋势。

## 项目亮点

| 特性 | 说明 |
|---------|------|
| 混合采集 | Trending 页面(HTML) 发现热门 + REST API 获取详情 |
| 速率限制处理 | 指数退避、条件请求(ETag)、令牌桶 |
| 时序追踪 | 每日 Star/Fork 快照，计算增长速度 |
| 降级策略 | 不填 Token 也能跑，API 挂了自动切换 Trending 数据 |

## 快速开始

```bash
pip install -r requirements.txt
python main.py fetch-trending          # 抓取今日热门
python main.py fetch-trending --since weekly  # 抓取本周热门
python main.py update-stats            # 更新已追踪项目
python main.py dashboard               # 启动仪表盘 -> http://localhost:8503
python main.py schedule --interval 6   # 每6小时自动跑
```

## GitHub Token（可选）

```bash
set GITHUB_TOKEN=ghp_xxxxxxxxxxxx
```

不填: 每小时60次 / 填了: 每小时5000次

## 项目结构

```
github-trend-tracker/
  main.py                  CLI入口
  config.py                配置文件
  fetcher/
    trending.py            BeautifulSoup 爬取 Trending 页面
    api_client.py          带速率限制处理的 GitHub API 客户端
  models/
    database.py            SQLite + SQLAlchemy (Repo + DailyStats)
  dashboard/
    app.py                 Streamlit 仪表盘 (4页)
  utils/
    rate_limiter.py        令牌桶 + 指数退避
  data/
    github_trends.db       SQLite数据库(自动生成)
```

## 仪表盘页面

- **当前热门**: 最新热门项目、语言饼图
- **Star增长**: 每日增长折线图对比
- **语言趋势**: 各语言占比与排名
- **增长排行**: 近期增长最快的项目
