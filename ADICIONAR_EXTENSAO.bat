@echo off
rem Dejavu Forensics 2.0 - criar extensao nova (Windows, codigo-fonte com Python)
rem 1) coloque 30+ arquivos em extensoes_novas\<ext>\   2) rode este arquivo
cd /d "%~dp0"
set EXT=%1
if "%EXT%"=="" set /p EXT=Qual extensao quer criar? (ex.: psd):
python -m dejavu_forensics nova-extensao %EXT%
pause
