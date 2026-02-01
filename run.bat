@echo off
echo Starting Campus Interview Platform...
call venv\Scripts\activate.bat

start http://localhost:8000

uvicorn app.main:app --reload --host 0.0.0.0
pause
