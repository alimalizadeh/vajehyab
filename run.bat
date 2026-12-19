@echo off
rem UTF-8 launcher for Windows consoles.
rem Double-click to start the interactive demo with the sample corpus,
rem or pass normal main.py arguments, for example: run.bat --demo
chcp 65001 >nul
set "PYTHONUTF8=1"

if "%~1"=="" (
    python "%~dp0main.py" --corpus "%~dp0data\sample_corpus.txt"
) else (
    python "%~dp0main.py" %*
)

if /I "%~1"=="--demo" pause
