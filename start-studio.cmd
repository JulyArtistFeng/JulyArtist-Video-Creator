@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "PYEXE=.venv\Scripts\python.exe"
if exist "%PYEXE%" goto install
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -m venv .venv || goto failed
goto install
:python
python -m venv .venv || goto failed
:install
"%PYEXE%" -c "import sys; assert sys.version_info >= (3,11)" || goto failed
"%PYEXE%" -m pip --disable-pip-version-check install . || goto failed
if "%~1"=="--check" (
    "%PYEXE%" -m july studio --help || goto failed
    exit /b 0
)
if /i "%~1"=="--atelier" (
    "%PYEXE%" -m july.atelier_desk || goto failed
    exit /b 0
)
set "CONFIG=examples\observatory.json"
if exist "local\channel.json" set "CONFIG=local\channel.json"
set "VOICEOPT="
if exist "local\voice-profile.json" set "VOICEOPT=--voice-profile local\voice-profile.json"
if /i "%~1"=="--experiments" (
    set "CONFIG=examples\experiments.json"
    set "JULY_HOME=studio\experiments"
    set "VOICEOPT="
)
"%PYEXE%" -m july --config "%CONFIG%" %VOICEOPT% studio --open || goto failed
exit /b 0
:failed
echo Startup failed. Check Python 3.11+, pip and docs\DEPLOY.md.
if not "%~1"=="--check" pause
exit /b 1
