@echo off
setlocal
pushd "%~dp0"
if defined VIRTUAL_ENV (
  "%VIRTUAL_ENV%\Scripts\python.exe" -B -Es -X utf8 -m sdk.center %*
) else (
  py -3 -B -Es -X utf8 -m sdk.center %*
)
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" pause
exit /b %RC%
