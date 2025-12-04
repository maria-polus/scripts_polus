@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ================================================================================
echo AUVO EQUIPMENTS EXPORT - Script de Execução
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

:: Verificar credenciais
echo.
echo 🔑 Verificando credenciais da API Auvo...
if defined AUVO_API_KEY (
    echo ✅ AUVO_API_KEY configurado
) else (
    echo ⚠️  AUVO_API_KEY não encontrado
    echo.
    set /p AUVO_API_KEY="Digite o AUVO_API_KEY: "
)

if defined AUVO_API_TOKEN (
    echo ✅ AUVO_API_TOKEN configurado
) else (
    echo ⚠️  AUVO_API_TOKEN não encontrado
    echo.
    set /p AUVO_API_TOKEN="Digite o AUVO_API_TOKEN: "
)

if "!AUVO_API_KEY!"=="" (
    echo ❌ API KEY não fornecida. O script não pode continuar.
    pause
    exit /b 1
)

if "!AUVO_API_TOKEN!"=="" (
    echo ❌ API TOKEN não fornecido. O script não pode continuar.
    pause
    exit /b 1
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

:: Escolher categoria de equipamento
:escolher
echo.
echo ================================================================================
echo 📋 Escolha a categoria de equipamento para exportar:
echo ================================================================================
echo.
echo   1. RCD
echo   2. EMD
echo   3. CONECTIVIDADE (Chips)
echo   4. Clientes com Localização de Chips
echo   5. Sair
echo.
set /p OPCAO="Digite o número da opção desejada (1-5): "

if "%OPCAO%"=="1" (
    set SCRIPT=auvo_equipments_rcd.py
    set CATEGORIA=RCD
) else if "%OPCAO%"=="2" (
    set SCRIPT=auvo_equipments_emd.py
    set CATEGORIA=EMD
) else if "%OPCAO%"=="3" (
    set SCRIPT=auvo_equipments_chips.py
    set CATEGORIA=CONECTIVIDADE
) else if "%OPCAO%"=="4" (
    set SCRIPT=auvo_clients_location_chips.py
    set CATEGORIA=Clientes com Localização
) else if "%OPCAO%"=="5" (
    echo.
    echo 👋 Saindo...
    timeout /t 2 >nul
    exit /b 0
) else (
    echo.
    echo ❌ Opção inválida! Digite 1, 2, 3, 4 ou 5.
    pause
    goto :escolher
)

:: Executar script
echo.
echo ================================================================================
echo 🚀 Executando exportação de %CATEGORIA%...
echo ================================================================================
echo.

:: Configurar encoding UTF-8 para o output
set PYTHONIOENCODING=utf-8

:: Executar o script
python %SCRIPT%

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
