@echo off
setlocal
set "GIN_SCRIPT=%~dp0..\scripts\gin"
where py >nul 2>nul
if %errorlevel%==0 (py -3 -X utf8 "%GIN_SCRIPT%" %*) else (python -X utf8 "%GIN_SCRIPT%" %*)
exit /b
