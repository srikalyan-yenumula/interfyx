@echo off
echo Setting up Campus Interview Platform...

echo 1. Installing dependencies...
call venv\Scripts\activate.bat
pip install -r requirements.txt
pip install pydantic-settings

echo 2. Initializing Database...
python init_db_script.py
if %errorlevel% neq 0 (
    echo Database initialization failed. Please check your .env credentials.
    pause
    exit /b %errorlevel%
)

echo 3. Creating Migrations...
alembic revision --autogenerate -m "Initial_Setup"

echo 4. Applying Migrations...
alembic upgrade head

echo Setup complete! You can now use run.bat to start the server.
pause
