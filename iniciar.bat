@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo [TERMINAL] Pasta: %CD%

if not exist ".env" (
    echo [ERRO] Arquivo .env nao encontrado. Copie .env.example para .env e preencha.
    pause
    exit /b 1
)

rem --- Procura um Python compativel (3.12, 3.11 ou 3.10) ---
rem As dependencias fixadas (PyQt5, Pillow) nao tem pacote pronto para 3.13+.
set "PY_CMD="
set "PY_TAG="
for %%V in (3.12 3.11 3.10) do (
    if not defined PY_CMD (
        py -%%V -c "import sys" >nul 2>nul && (
            set "PY_CMD=py -%%V"
            set "PY_TAG=%%V"
        )
    )
)
if not defined PY_CMD (
    echo [ERRO] Python 3.10, 3.11 ou 3.12 nao encontrado.
    echo        Seu Python atual talvez seja muito novo ^(3.13 ou superior^).
    echo        Instale o Python 3.12 em: https://www.python.org/downloads/release/python-3129/
    echo        Marque "Add python.exe to PATH" e depois rode este arquivo de novo.
    pause
    exit /b 1
)
echo [TERMINAL] Usando Python %PY_TAG%

rem --- Se a .venv foi criada com outra versao, recria ---
if exist ".venv\pyvenv.cfg" (
    findstr /b /c:"version = %PY_TAG%." ".venv\pyvenv.cfg" >nul 2>nul
    if errorlevel 1 (
        echo [TERMINAL] .venv de outra versao do Python. Recriando ...
        rmdir /s /q ".venv"
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [TERMINAL] Criando ambiente virtual .venv ...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERRO] Nao foi possivel criar o ambiente virtual.
        pause
        exit /b 1
    )
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"

set "STAMP=.venv\.requirements.installed"
set "NEED_INSTALL=1"
if exist "%STAMP%" (
    fc /b requirements.txt "%STAMP%" >nul 2>nul && set "NEED_INSTALL=0"
)
if "%NEED_INSTALL%"=="1" (
    echo [TERMINAL] Instalando dependencias ...
    "%VENV_PY%" -m pip install --upgrade pip
    "%VENV_PY%" -m pip install --only-binary=:all: -r requirements.txt
    if errorlevel 1 (
        echo [ERRO] Falha ao instalar as dependencias. Verifique a internet.
        pause
        exit /b 1
    )
    copy /y requirements.txt "%STAMP%" >nul
)

set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

echo [TERMINAL] Iniciando ...
"%VENV_PY%" -m app247_terminal
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [TERMINAL] Encerrado com codigo %EXIT_CODE%. Veja o log em data\logs\terminal.log
    pause
)
exit /b %EXIT_CODE%
