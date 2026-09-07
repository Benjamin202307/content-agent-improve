@echo off
rem Content Agent API backend - uvicorn on 127.0.0.1:8918
cd /d D:\content-agent-improve
D:\content-agent-improve\.venv\Scripts\uvicorn.exe api.server:app --host 127.0.0.1 --port 8918
pause
