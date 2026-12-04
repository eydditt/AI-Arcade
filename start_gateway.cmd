@echo off
cd /d "%~dp0"
gateway\.venv\Scripts\python.exe -m uvicorn gateway.main:app --host 127.0.0.1 --port 8100 --no-access-log
