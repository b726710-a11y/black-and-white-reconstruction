@echo off
setlocal
set "ARCHIVE=%USERPROFILE%\BW-Pentru-Chat\BW-Referinte-01.zip"
if not "%~1"=="" set "ARCHIVE=%~f1"
if not exist "%ARCHIVE%" (
  echo Drag the local reference ZIP onto start.cmd or pass its path.
  pause
  exit /b 2
)
pushd "%~dp0"
if defined VIRTUAL_ENV (
  "%VIRTUAL_ENV%\Scripts\python.exe" -B -Es -X utf8 -m sdk.landscape --archive "%ARCHIVE%" --client "Windows\session.exe"
) else (
  py -3 -B -Es -X utf8 -m sdk.landscape --archive "%ARCHIVE%" --client "Windows\session.exe"
)
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" pause
exit /b %RC%
