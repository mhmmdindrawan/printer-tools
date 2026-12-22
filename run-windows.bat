@echo off
cd /d "%~dp0"
py -3 -c "import serial" 2>nul || py -3 -m pip install --user -r requirements.txt || goto :error
start "" pyw -3 -m printer_tools
exit /b 0
:error
echo Python 3.8 or newer is required: https://www.python.org/downloads/
pause
exit /b 1
