@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
chcp 65001 >nul
set "PY=%PAPERFONT_PYTHON%"
if not defined PY if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY if exist "D:\tools\envs\sdt\Scripts\python.exe" set "PY=D:\tools\envs\sdt\Scripts\python.exe"
if not defined PY set "PY=python"
"%PY%" -u "paperfont\train.py"
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" (
  echo OK - build\paperfont\Paper6763.gfont
) else (
  echo Training failed. Check the images in paperfont\inbox and the message above.
)
if /I not "%~1"=="--auto" pause
exit /b %RC%
