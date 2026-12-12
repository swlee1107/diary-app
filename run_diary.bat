@echo off
cd /d "%~dp0"
set PYTHONPATH=%PYTHONPATH%;%cd%
pythonw src\main.py