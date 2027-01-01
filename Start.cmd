@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv || goto fail
)
call .venv\Scripts\activate.bat || goto fail
python -c "import yt_dlp, yt_dlp_ejs" 2>nul || (
  python -m pip install -U "yt-dlp[default]" || goto fail
)
python quicktube.py
if errorlevel 1 goto fail
exit /b
:fail
echo Setup or launch failed. Check Python and your internet connection.
pause
