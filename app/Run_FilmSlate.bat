@echo off
cd /d "%~dp0"
if exist ".python\python.exe" (
    ".python\python.exe" launch.py
) else (
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" launch.py
    ) else (
        python launch.py
    )
)
pause
