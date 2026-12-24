@echo off
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m model.center
pause
