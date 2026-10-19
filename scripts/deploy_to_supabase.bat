@echo off
rem Copies the local build database (Docker, port 5433) into Supabase.
rem REPLACES the tables in Supabase's public schema with the local ones.
cd /d "%~dp0.."

for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
    if "%%a"=="SUPABASE_DATABASE_URL" set "SUPABASE_DATABASE_URL=%%b"
)
if "%SUPABASE_DATABASE_URL%"=="" (
    echo SUPABASE_DATABASE_URL is missing from .env
    exit /b 1
)

echo This will REPLACE all Polimap tables in Supabase with your local database.
set /p CONFIRM=Type DEPLOY to continue:
if not "%CONFIRM%"=="DEPLOY" (
    echo Cancelled.
    exit /b 1
)

if not exist backups mkdir backups

rem reports and suggestions sent on the live site exist only there: bring them home first, or the restore wipes them
set "PYTHONPATH=."
.venv\Scripts\python.exe -m packages.ingest.flows pull-forms || exit /b 1

rem Only the public schema: Supabase manages its own schemas and already has
rem the vector and pg_trgm extensions enabled by the migrations.
echo Dumping local database...
docker run --rm -v "%cd%\backups:/backups" postgres:17 pg_dump ^
    "postgresql://polimap:polimap@host.docker.internal:5433/polimap" ^
    --schema=public --no-owner --no-privileges -Fc -f /backups/polimap.dump || exit /b 1

echo Restoring into Supabase (this can take a while for large data)...
docker run --rm -v "%cd%\backups:/backups" postgres:17 pg_restore ^
    --clean --if-exists --no-owner --no-privileges --jobs 4 ^
    -d "%SUPABASE_DATABASE_URL%" /backups/polimap.dump || exit /b 1

echo Done. Supabase now holds the local data.
