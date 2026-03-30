@echo off
cd /d "%~dp0"
echo --- Face Recognition Attendance System ---
echo.
echo Using Python 3.13...
py -3.13 kivy_app.py
echo.
if %errorlevel% neq 0 (
    echo.
    echo System crashed or closed unexpectedly.
    echo Error Code: %errorlevel%
)
pause
