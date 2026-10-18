@echo off
rem Saves a compressed copy of the whole database to backups\polimap-YYYYMMDD.dump
rem (pg_dump custom format; restore with: pg_restore -d <database url> --clean <file>).
rem Keeps the newest 6 copies. Run by the monthly update; safe to run by hand.
cd /d "%~dp0.."
if not exist backups mkdir backups
where docker >nul 2>nul || set "PATH=%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
set "OUT=backups\polimap-%DATE:~-4%%DATE:~3,2%%DATE:~0,2%.dump"
docker compose exec -T postgres pg_dump -U polimap -Fc polimap > "%OUT%"
if errorlevel 1 (
    echo Backup FAILED
    exit /b 1
)
echo Saved %OUT%
rem keep the newest 6 backups
for /f "skip=6 delims=" %%F in ('dir /b /o-d backups\polimap-*.dump') do del "backups\%%F"
