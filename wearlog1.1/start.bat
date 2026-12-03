@echo off
chcp 65001 >nul
cd /d "%~dp0"
for %%V in (3.12 3.11 3.10 3.9) do (
    py -%%V -V >nul 2>&1
    if not errorlevel 1 (
        py -%%V launch.py %*
        goto finish
    )
)
python launch.py %*
:finish
if errorlevel 1 pause
