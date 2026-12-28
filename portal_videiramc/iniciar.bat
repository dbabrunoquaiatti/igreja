@echo off
cd /d "%~dp0"
python -c "import icalendar, recurring_ical_events, tzdata, PIL" 2>nul
if errorlevel 1 (
    echo Instalando o que o portal precisa, aguarde...
    python -m pip install -r requirements.txt
)
start "" http://localhost:8090
python servidor.py
pause
