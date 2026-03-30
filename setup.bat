@echo off
setlocal
cd /d "%~dp0"
echo --- Face Recognition Attendance System Setup ---
echo.
echo [1/4] Installing CMake on Python 3.13...
py -3.13 -m pip install cmake

echo [2/4] Installing pre-compiled Dlib for Python 3.13...
py -3.13 -m pip install https://github.com/omwaman1/dlib/releases/download/dlib/dlib-19.24.99-cp313-cp313-win_amd64.whl

echo [3/4] Installing other requirements...
py -3.13 -m pip install -r requirements.txt

echo [4/4] Fixing compatibility for Face Recognition...
py -3.13 -m pip install setuptools==69.5.1

echo.
echo --- Setup Complete ---
echo.
echo IMPORTANT: You have multiple Python versions installed.
echo Always run these scripts with Python 3.13 (from Microsoft Store).
echo.
echo To register: py -3.13 register.py
echo To start:    py -3.13 main.py (or use start.bat)
echo.
pause
