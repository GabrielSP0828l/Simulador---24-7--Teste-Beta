@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo [ERRO] Rode primeiro o iniciar.bat para criar o ambiente ^(.venv^).
    pause
    exit /b 1
)
echo [BETA] Terminal web de teste. Em outro terminal rode: ngrok http 8090
".venv\Scripts\python.exe" web_beta\server.py
pause
