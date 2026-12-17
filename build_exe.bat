@echo off
REM ---------------------------------------------------------------
REM Gera o executavel do Dejavu Forensics 2.0 com PyInstaller.
REM
REM O torch fica de fora de proposito: sao 521 MB so dele, e o nucleo
REM (carving das 16 classes + redes MLP + auditoria) nao precisa.
REM A camada 3 (Transformer de bytes) continua disponivel na versao
REM Python, para quem for reproduzir os experimentos da tese.
REM
REM Saida: dist\DejavuForensics2\DejavuForensics2.exe
REM ---------------------------------------------------------------
title Gerando o executavel do Dejavu Forensics 2.0
cd /d "%~dp0"

python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Instalando o PyInstaller...
    python -m pip install pyinstaller
)

echo.
echo Empacotando... isso leva alguns minutos.
echo.

python -m PyInstaller --noconfirm --clean --windowed ^
  --name DejavuForensics2 ^
  --collect-submodules sklearn ^
  --collect-submodules scipy ^
  --exclude-module torch ^
  --exclude-module torchvision ^
  --exclude-module torchaudio ^
  --exclude-module matplotlib ^
  --exclude-module pandas ^
  --exclude-module IPython ^
  --exclude-module notebook ^
  --exclude-module pytest ^
  dejavu_forensics_gui.py

if errorlevel 1 (
    echo.
    echo  Falhou o empacotamento.
    pause
    exit /b 1
)

REM Os modelos ficam FORA do executavel, ao lado dele, para poderem ser
REM retreinados e trocados sem gerar o .exe de novo.
if exist modelos (
    echo Copiando os modelos treinados...
    xcopy /E /I /Y modelos "dist\DejavuForensics2\modelos" >nul
)
if exist dados\rotulos.csv (
    if not exist "dist\DejavuForensics2\dados" mkdir "dist\DejavuForensics2\dados"
    copy /Y dados\rotulos.csv "dist\DejavuForensics2\dados\" >nul
)
copy /Y README.md "dist\DejavuForensics2\" >nul 2>&1
copy /Y README.pt-BR.md "dist\DejavuForensics2\" >nul 2>&1
copy /Y RESULTADOS.md "dist\DejavuForensics2\" >nul 2>&1
copy /Y RESULTS.md "dist\DejavuForensics2\" >nul 2>&1

echo.
echo  Pronto: dist\DejavuForensics2\DejavuForensics2.exe
echo.
pause
