@echo off
chcp 65001 >nul
title My Diary 설치

echo ================================================
echo   My Diary (일기장) Windows 바로가기 설치
echo ================================================
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"

echo.
pause
