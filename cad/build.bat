@echo off
rem Export the fixture STLs:  build.bat [PATTERN_DIR] [--stl-dir DIR] [--only PART ...] [--all] [--openscad PATH]
rem With PATTERN_DIR the pattern parts are named stl\NAME_wire_set_jig.stl etc; without it the placeholder is used.
rem All the work is done by tools\cmp.py; this file only finds Python.  Options: build.bat -h
setlocal
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY python3 -c "import sys" >nul 2>nul && set "PY=python3"
if not defined PY echo Python 3 was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this again.
if not defined PY exit /b 1
%PY% "%~dp0..\tools\cmp.py" build %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Something went wrong. To check the setup run:  %PY% "%~dp0..\tools\cmp.py" doctor
exit /b %RC%
