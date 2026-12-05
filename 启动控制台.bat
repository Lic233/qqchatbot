@echo off
cd /d "%~dp0"

rem Prefer pyw (no console window); fall back to py (console stays for debug)
where pyw >nul 2>nul
if errorlevel 1 (
    py -3.12 qqbot_gui.py
) else (
    start "" pyw -3.12 qqbot_gui.py
)
