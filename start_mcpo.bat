@echo off
rem ============================================================
rem Apifox agent - mcpo 启动脚本 (OpenWebUI 挂载入口)
rem 监听 127.0.0.1:8010 (绝不触碰 8000 / PID 17240)
rem 依赖: uv (uvx mcpo), 项目 Python 3.14 (mcp/oracledb/requests)
rem ============================================================
cd /d "%~dp0"
python -X utf8 _tools\mcpo_start.py
