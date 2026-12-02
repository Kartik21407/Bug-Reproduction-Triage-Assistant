@echo off
rem Double-click to run the JMeter load test against the live site.
rem It asks for the test account, runs 10 users x 10 rounds and opens the report.

setlocal
cd /d "%~dp0"

set "JMETER=%USERPROFILE%\Downloads\apache-jmeter-5.6.3\apache-jmeter-5.6.3\bin\jmeter.bat"
if not exist "%JMETER%" (
  echo JMeter not found at %JMETER%
  pause
  exit /b 1
)

echo.
echo  Load test of the live Bug Triage Assistant
echo  Use the TEST account you registered on the site, not your real one.
echo.
set /p "EMAIL=Test account email: "
set /p "PASSWORD=Test account password: "

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set "TS=%%i"
set "OUT=%USERPROFILE%\Downloads\jmeter-results\%TS%"
mkdir "%OUT%" 2>nul

echo.
echo  Running... this takes 1 to 3 minutes. Do not close this window.
echo.
call "%JMETER%" -n -t triage-load.jmx -q triage-load.properties "-Jemail=%EMAIL%" "-Jpassword=%PASSWORD%" -l "%OUT%\results.jtl" -j "%OUT%\jmeter.log" -e -o "%OUT%\report" 2>nul

echo.
echo  Done. Look at "Err:" in the last summary line above: it should be 0.
echo  The report is in %OUT%\report
start "" "%OUT%\report\index.html"
pause
