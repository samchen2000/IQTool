@echo off
setlocal

REM Switch to the directory of this batch file
cd /d "%~dp0"

echo ========================================================
echo   Google Workspace All-in-One Dashboard Launcher
echo ========================================================
echo.

REM 1. Check Node.js and Python
where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js not found. Please install Node.js v20 or later.
    pause
    exit /b 1
)

set "HAS_PYTHON=1"
where python >nul 2>nul
if errorlevel 1 set "HAS_PYTHON=0"

REM 2. Install npm packages on first run
if exist "node_modules" goto :DEPS_OK
echo [1/3] Installing npm dependencies...
call npm install
if errorlevel 1 (
    echo [ERROR] npm install failed.
    pause
    exit /b 1
)
goto :START_PROXY

:DEPS_OK
echo [1/3] node_modules found, skipping npm install.

:START_PROXY
REM 3. Start Python Google News RSS Proxy on Port 5178
if not "%HAS_PYTHON%"=="1" goto :SKIP_PROXY
echo [2/3] Starting Python Google News RSS Proxy at http://127.0.0.1:5178 ...
start "Google News RSS Proxy - Port 5178" /min /D "%~dp0" cmd /k python server\news_rss_server.py
timeout /t 2 /nobreak >nul
goto :START_VITE

:SKIP_PROXY
echo [2/3] Python not found, skipping RSS Proxy - Demo Mode news remains available.

:START_VITE
REM 4. Open browser after 2s and start Vite dev server on Port 5173
echo [3/3] Starting Frontend Dashboard at http://localhost:5173 ...
echo       Press Ctrl+C to stop the frontend server.
echo.
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:5173"
call npm run dev -- --port 5173

endlocal
