@echo off
chcp 65001 >nul
title AI Interior Planner - Launcher
echo ============================================
echo   AI Interior Planner - запуск back + front
echo ============================================
echo.

set ROOT=%~dp0

echo [1/2] Запускаю BACKEND (порт 8000)...
start "BACKEND :8000" cmd /k "cd /d "%ROOT%apps\backend" && call venv\Scripts\activate && uvicorn app.main:app --port 8000"

echo [2/2] Запускаю FRONTEND (порт 3000)...
start "FRONTEND :3000" cmd /k "cd /d "%ROOT%apps\frontend" && npm run dev"

echo.
echo Готово. Открылись два окна:
echo   - BACKEND  : http://localhost:8000  (документация: /docs)
echo   - FRONTEND : http://localhost:3000
echo.
echo Подожди ~10-15 секунд пока оба поднимутся, потом открой:
echo   http://localhost:3000
echo.
echo Чтобы остановить - просто закрой оба чёрных окна.
echo Это окно можно закрыть.
pause
