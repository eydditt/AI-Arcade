@echo off
cd /d "%~dp0"
mystery\.venv\Scripts\python.exe -m uvicorn mystery.main:app --host 127.0.0.1 --port 8101 --no-access-log
