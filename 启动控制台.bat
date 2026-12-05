@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 优先用 pyw（不带黑框）；找不到就退回 py，会有个控制台窗口陪着
where pyw >nul 2>nul
if errorlevel 1 (
    py -3.12 qqbot_gui.py
) else (
    start "" pyw -3.12 qqbot_gui.py
)
