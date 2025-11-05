@echo off
echo Starting BTC Ledger...
echo.
echo Installing dependencies...
pip install -r requirements.txt
echo.
echo Starting server...
echo Open http://localhost:8000 in your browser
echo.
uvicorn app:app --reload --host 0.0.0.0 --port 8000

