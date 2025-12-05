@echo off
chcp 65001 > nul
title Conecta Aula - Inicializador

echo.
echo ========================================
echo 🚀 CONECTA AULA - INICIALIZADOR
echo ========================================
echo.

:: Verificar se estamos no diretório correto
if not exist "app.py" (
    echo ❌ ERRO: app.py não encontrado!
    echo    Execute este script no diretório raiz do projeto.
    echo.
    pause
    exit /b 1
)

:: Verificar se o ambiente virtual existe
if exist "venv\Scripts\python.exe" (
    echo ✅ Ambiente virtual encontrado!
    set PYTHON_CMD=venv\Scripts\python.exe
) else (
    echo ⚠️  Ambiente virtual não encontrado, usando Python do sistema.
    set PYTHON_CMD=python
)

:: Verificar dependências
echo.
echo 🔍 Verificando dependências...
%PYTHON_CMD% -c "import flask, flask_wtf, flask_login" 2>nul
if %ERRORLEVEL% neq 0 (
    echo ❌ Dependências não encontradas!
    echo 💡 Instalando dependências...
    %PYTHON_CMD% -m pip install -r requirements.txt
    if %ERRORLEVEL% neq 0 (
        echo ❌ Erro ao instalar dependências!
        echo    Tente executar manualmente: pip install -r requirements.txt
        pause
        exit /b 1
    )
    echo ✅ Dependências instaladas!
) else (
    echo ✅ Dependências OK!
)

:: Testar importação da aplicação
echo.
echo 🧪 Testando aplicação...
%PYTHON_CMD% -c "import app; print('✅ Import OK!')" 2>nul
if %ERRORLEVEL% neq 0 (
    echo ❌ Erro ao importar aplicação!
    echo    Verifique se todas as dependências estão corretas.
    pause
    exit /b 1
)

:: Iniciar aplicação
echo.
echo 🎯 Iniciando o Conecta Aula...
echo 📍 Acesse: http://127.0.0.1:5000
echo 🔑 Admin: admin@admin.com / admin123
echo.
echo ========================================
echo Pressione Ctrl+C para parar o servidor
echo ========================================
echo.

%PYTHON_CMD% app.py

echo.
echo 👋 Servidor parado.
pause
