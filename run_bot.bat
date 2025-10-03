@echo off
setlocal enableextensions
cd /d D:\project
if not exist .venv ( python -m venv .venv )
call .\.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r .\requirements.txt
python -m bot.main
