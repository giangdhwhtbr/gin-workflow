@echo off
setlocal
set "GIN_QA_SCRIPT=%~dp0..\scripts\gin-qa"
where py >nul 2>nul
if %errorlevel%==0 (py -3 -X utf8 "%GIN_QA_SCRIPT%" %*) else (python -X utf8 "%GIN_QA_SCRIPT%" %*)
exit /b
