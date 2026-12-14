@echo off
setlocal
cd /d "%~dp0"
where.exe uv >nul 2>&1 || goto :missing
where.exe npm.cmd >nul 2>&1 || goto :missing
if not exist "apps\web\node_modules\.bin\vite.cmd" (
    call npm.cmd --prefix apps/web ci || goto :failed
)
call npm.cmd --prefix apps/web run build || goto :failed
uv run --project apps/api --locked --no-dev --extra desktop apps/desktop/launch.py || goto :failed
exit /b 0

:missing
echo ResearchFlow needs Node.js with npm and Python's uv package manager.
:failed
echo See README.md for setup instructions.
pause
exit /b 1
