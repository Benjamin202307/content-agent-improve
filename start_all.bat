@echo off
rem Launch Content Agent (backend API + web frontend) in separate windows
start "Content Agent API" cmd /k call D:\content-agent-improve\start_backend.bat
start "Content Agent Web" cmd /k call D:\content-agent-improve\start_frontend.bat
