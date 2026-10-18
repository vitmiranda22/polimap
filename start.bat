@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Setting up Python environment, this only happens once...
    python -m venv .venv
    .venv\Scripts\pip install -q sqlalchemy pydantic pydantic-settings pgvector "psycopg[binary]" httpx fastapi uvicorn alembic numpy
)

if not exist "apps\web\node_modules" (
    echo Installing web dependencies, this only happens once...
    pushd apps\web
    call npm install
    popd
)

echo Starting local database...
where docker >nul 2>nul || set "PATH=%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
docker compose up -d --wait postgres || (
    echo Could not start the local database. Is Docker Desktop running?
    pause
    exit /b 1
)

rem stop servers left over from a previous run, otherwise the browser lands on a stale one
powershell -NoProfile -Command "Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 3000,8123 } | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"

echo Starting API server...
start "Polimap API" cmd /k ".venv\Scripts\uvicorn packages.api.main:app --port 8123"

echo Starting web app...
start "Polimap Web" cmd /k "cd apps\web && set "NEXT_PUBLIC_API_URL=http://localhost:8123"&& npm run dev"

timeout /t 5 /nobreak >nul
start http://localhost:3000
