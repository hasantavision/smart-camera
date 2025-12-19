@echo off
REM Smart Camera Application Launcher
REM Uses micromamba environment 'smartcam'

echo ============================================================
echo Smart Camera Application
echo ============================================================
echo.

REM Check if we're in the correct directory
if not exist "src\main.py" (
    echo ERROR: src\main.py not found!
    echo Please run this script from the project root directory.
    pause
    exit /b 1
)

REM Launch the application
echo Starting application...
echo.
micromamba run -n smartcam python src/main.py

REM Check exit code
if %ERRORLEVEL% neq 0 (
    echo.
    echo ============================================================
    echo Application exited with error code: %ERRORLEVEL%
    echo Check the log file for details
    echo ============================================================
    pause
)
