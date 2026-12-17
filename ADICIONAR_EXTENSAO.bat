@echo off
rem Dejavu Forensics 2.0 - criar extensao nova (Windows, codigo-fonte com Python)
rem 1) coloque 1000 arquivos (minimo 10) em extensoes_novas\<ext>\   2) rode este arquivo
rem    put 1000 files (at least 10) in extensoes_novas\<ext>\, then run this file
cd /d "%~dp0"
set EXT=%1
if "%EXT%"=="" set /p EXT=Extensao / Extension (ex.: psd):
python -m dejavu_forensics nova-extensao %EXT%
pause
