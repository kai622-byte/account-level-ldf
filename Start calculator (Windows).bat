@echo off
setlocal
cd /d "%~dp0"
title Account loss development calculator

set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if errorlevel 1 (
    echo First run: installing uv, the tool that sets up Python for the calculator.
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
)
where uv >nul 2>nul
if errorlevel 1 (
    echo.
    echo uv could not be installed. Your IT policy may block downloads from astral.sh.
    pause
    exit /b 1
)

if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
    mkdir "%USERPROFILE%\.streamlit" 2>nul
    (echo [general]& echo email = "")> "%USERPROFILE%\.streamlit\credentials.toml"
)

echo Starting the calculator. The first run downloads Python and its libraries and can take a few minutes.
echo The calculator opens in your browser. Close this window to stop it.
uv run --no-dev streamlit run src\ldf\features\calculator\app.py --server.address localhost --browser.gatherUsageStats false
if errorlevel 1 pause
