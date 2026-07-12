@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo   GitHub Trending Tracker
echo ========================================
echo.
echo   [1] 抓取今日 Trending
echo   [2] 抓取本周 Trending
echo   [3] 更新已追踪项目数据
echo   [4] 启动仪表盘 (http://localhost:8503)
echo   [5] 安装依赖 (pip install)
echo   [0] 退出
echo.
set /p choice="请输入选项: "

if "%choice%"=="1" python main.py fetch-trending
if "%choice%"=="2" python main.py fetch-trending --since weekly
if "%choice%"=="3" python main.py update-stats
if "%choice%"=="4" python main.py dashboard
if "%choice%"=="5" pip install -r requirements.txt
if "%choice%"=="0" exit

pause
