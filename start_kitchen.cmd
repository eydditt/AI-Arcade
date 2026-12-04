@echo off
cd /d "%~dp0"
kitchen\.venv\Scripts\python.exe -m uvicorn kitchen.main:app --host 127.0.0.1 --port 8102 --no-access-log
