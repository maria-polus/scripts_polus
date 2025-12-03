@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ================================================================================
echo KITE iccid export - Script de Execução
echo ================================================================================
echo.

:: Verificar se Python está instalado
echo 🔍 Verificando Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python não encontrado. Por favor, instale Python 3.8 ou superior.
    echo    Download: https://www.python.org/downloads/
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo ✅ Python encontrado: %PYTHON_VERSION%

:: Verificar se pip está instalado
echo 🔍 Verificando pip...
pip --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ pip não encontrado. Instalando pip...
    python -m ensurepip --upgrade
)
for /f "tokens=*" %%i in ('pip --version 2^>^&1') do set PIP_VERSION=%%i
echo ✅ pip encontrado: %PIP_VERSION%

:: Verificar e instalar dependências
echo.
echo 📦 Verificando dependências...

set MISSING_PACKAGES=

:: Verificar requests
pip show requests >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✅ requests instalado
) else (
    echo   ⚠️  requests não encontrado
    set MISSING_PACKAGES=!MISSING_PACKAGES! requests
)

:: Verificar pandas
pip show pandas >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✅ pandas instalado
) else (
    echo   ⚠️  pandas não encontrado
    set MISSING_PACKAGES=!MISSING_PACKAGES! pandas
)

:: Verificar python-dotenv
pip show python-dotenv >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✅ python-dotenv instalado
) else (
    echo   ⚠️  python-dotenv não encontrado
    set MISSING_PACKAGES=!MISSING_PACKAGES! python-dotenv
)

:: Instalar pacotes faltantes
if not "!MISSING_PACKAGES!"=="" (
    echo.
    echo 📥 Instalando dependências faltantes...
    for %%p in (!MISSING_PACKAGES!) do (
        echo   Instalando %%p...
        pip install %%p --quiet
        if %errorlevel% equ 0 (
            echo   ✅ %%p instalado com sucesso
        ) else (
            echo   ❌ Falha ao instalar %%p
        )
    )
) else (
    echo ✅ Todas as dependências já estão instaladas
)

:: Verificar certificado
echo.
echo 🔐 Verificando certificado SSL...
if exist "certificates\cert_and_key.pem" (
    echo ✅ Certificado encontrado: certificates\cert_and_key.pem
) else (
    echo ⚠️  Certificado não encontrado em: certificates\cert_and_key.pem
    echo    O script pode falhar se o certificado for necessário.
)

:: Verificar token
echo.
echo 🔑 Verificando token de acesso...
if defined KITE_TOKEN (
    echo ✅ Token configurado via variável de ambiente KITE_TOKEN
) else (
    echo ⚠️  Token não encontrado em variável de ambiente
    echo.
    set /p KITE_TOKEN="Digite o token da Kite (KITE_TOKEN): "
    
    if not "!KITE_TOKEN!"=="" (
        echo ✅ Token configurado para esta sessão
    ) else (
        echo ❌ Token não fornecido. O script pode falhar.
        echo    Pressione qualquer tecla para continuar ou Ctrl+C para cancelar...
        pause >nul
    )
)

:: Criar diretório CSV se não existir
echo.
echo 📁 Verificando diretório de saída...
if not exist "csv" (
    mkdir csv
    echo ✅ Diretório csv\ criado
) else (
    echo ✅ Diretório csv\ já existe
)

:: Executar script
echo.
echo ================================================================================
echo 🚀 Executando kite_iccid_export.py...
echo ================================================================================
echo.

:: Configurar encoding UTF-8 para o output
set PYTHONIOENCODING=utf-8

:: Executar o script
python kite_iccid_export.py

:: Verificar resultado
echo.
if %errorlevel% equ 0 (
    echo ================================================================================
    echo ✅ Script executado com sucesso!
    echo ================================================================================
    
    :: Mostrar arquivos gerados
    echo.
    echo 📄 Arquivos gerados em csv\:
    for %%f in (csv\*.csv) do (
        set size=%%~zf
        set /a size_kb=!size! / 1024
        echo   • %%~nxf ^(!size_kb! KB^)
    )
) else (
    echo ================================================================================
    echo ❌ Script falhou com código de erro: %errorlevel%
    echo ================================================================================
)

echo.
echo Pressione qualquer tecla para fechar...
pause >nul
