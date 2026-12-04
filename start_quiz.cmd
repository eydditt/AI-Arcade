@echo off
cd /d "%~dp0"
quiz\.venv\Scripts\python.exe -m uvicorn quiz.main:app --host 127.0.0.1 --port 8103 --no-access-log
