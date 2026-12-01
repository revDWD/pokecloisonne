@echo off
rem One-command new card:  make_card.bat ART_IMAGE [NAME] [--art-box X0,Y0,X1,Y1] [--no-build] [--yes]
rem Result: projects\NAME\ (project.json, svg, previews, reports, manufacturing, stls)
rem All the work is done by tools\cmp.py; this file only finds Python.  Options: make_card.bat -h
setlocal
if "%~1"=="" echo Usage: make_card.bat ART_IMAGE [NAME] [--art-box X0,Y0,X1,Y1] [--keep ...] [--ignore ...]   Run it from a Command Prompt or PowerShell window in this folder. & pause & exit /b 1
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY python3 -c "import sys" >nul 2>nul && set "PY=python3"
if not defined PY echo Python 3 was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this again.
if not defined PY exit /b 1
%PY% "%~dp0tools\cmp.py" make %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Something went wrong. If Windows Security blocked writing to this folder (Controlled folder access), allow OpenSCAD and Python or move the folder out of Pictures. To check the setup run:  %PY% "%~dp0tools\cmp.py" doctor
exit /b %RC%
