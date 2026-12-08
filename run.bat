@echo off
echo Installing Business Research Assistant...

echo Creating Python virtual environment...
python -m venv venv

echo Installing dependencies...
call venv\Scripts\activate
pip install -r requirements.txt

echo.
echo ========================================================
echo Business Research Assistant environment setup complete.
echo.
echo To start the backend, run:
echo call venv\Scripts\activate
echo uvicorn backend.main:app --reload
echo ========================================================
echo.
pause