@echo off
setlocal DisableDelayedExpansion
title Review Platform - One-click Start
cd /d "%~dp0"

echo ==============================================
echo   Internal Review Platform - One-click Start
echo ==============================================
echo.

REM -- step 0: check .env --
if not exist ".env" (
    echo [ERROR] Copy .env.example to .env and configure credentials and SITE_BASE_URL first.
    pause
    exit /b 1
)
set "COMPOSE_FILE=docker-compose.yml"
set "SITE_URL="
for /f "tokens=1,* delims==" %%A in ('findstr /B "SITE_BASE_URL=" .env') do set "SITE_URL=%%B"
if not defined SITE_URL (
    echo [ERROR] Configure SITE_BASE_URL in .env.
    pause
    exit /b 1
)
if /I "%SITE_URL:~0,8%"=="https://" set "COMPOSE_FILE=docker-compose.yml;compose.https.yml"

REM -- step 2: check Docker --
where docker >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Docker not found. Please install and start Docker Desktop first.
    pause
    exit /b 1
)

REM -- step 3: wait for Docker engine --
echo [1/4] Checking Docker engine...
docker info >nul 2>nul
if errorlevel 1 (
    echo [INFO] Docker engine not ready, trying to open Docker Desktop...
    if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
        start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
    ) else (
        echo [INFO] Docker Desktop.exe not found. Please open Docker Desktop manually.
    )
    for /l %%A in (1,1,60) do (
        timeout /t 2 /nobreak >nul
        docker info >nul 2>nul
        if not errorlevel 1 goto docker_ready
    )
    echo [ERROR] Docker engine not ready.
    pause
    exit /b 1
)
:docker_ready
echo [OK] Docker is ready
echo.

echo [2/4] Building and starting services...
docker compose up -d --build
if errorlevel 1 (
    echo [ERROR] Startup failed. Check .env and Docker configuration.
    pause
    exit /b 1
)
echo [3/4] Waiting for the configured site...
for /l %%A in (1,1,60) do (
    curl.exe -fsS --max-time 3 -o nul "%SITE_URL%/health" 2>nul
    if not errorlevel 1 goto ready
    timeout /t 2 /nobreak >nul
)
echo [WARN] Site not ready. Check DNS, HTTPS and docker compose logs app.
pause
exit /b 1
:ready
echo [4/4] Ready at %SITE_URL%
start "" "%SITE_URL%"
pause
