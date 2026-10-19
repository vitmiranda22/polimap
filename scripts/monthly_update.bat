@echo off
rem Monthly refresh: new votes, parties and placements, then the home page charts.
rem Scores are append-only, so each run adds a new month of history.
rem Scheduled every 4 weeks (Sunday 3am) by Windows Task Scheduler, "Polimap monthly update"; safe to run by hand.
cd /d "%~dp0.."
if not exist logs mkdir logs
for /f %%D in ('powershell -NoProfile -Command "Get-Date -Format yyyyMM"') do set "MONTH=%%D"
set "LOG=logs\monthly-%MONTH%.log"
set "PYTHONPATH=."
set "PYTHONIOENCODING=utf-8"

where docker >nul 2>nul || set "PATH=%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
docker compose up -d --wait postgres >> "%LOG%" 2>&1

rem a full copy of the database before anything changes
call scripts\backup_db.bat >> "%LOG%" 2>&1

rem the worldwide party/office rescan restarts from scratch each month
if exist affiliations_done.txt del affiliations_done.txt

rem readers' suggested politicians: looked up on Wikidata, listed with open error reports in reports
eview-<date>.md
for %%S in (
    pull-forms
    suggestions
    history
    scores-history
    nokken-poole
    brazil
    brazil-scores
    br-bills
    br-senate
    eu
    uk
    ca
    de
    fr
    es
    se
    nl
    it
    cl
    ar
    mx
    au
    pl
    cz
    no
    dk
    fi
    ie
    ch
    at
    pt
    executive
    merge
    match-seats
    affiliations
    party-countries
    fix-parties
    link-parties
    code-votes
    authority
    insights
    indexnow
) do (
    echo ==== %%S %DATE% %TIME% >> "%LOG%"
    .venv\Scripts\python.exe -m packages.ingest.flows %%S >> "%LOG%" 2>&1
)
echo ==== done %DATE% %TIME% >> "%LOG%"
