@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0preview.ps1"
if errorlevel 1 (
  echo.
  echo A previa nao conseguiu iniciar. Confira a mensagem acima.
  pause
)
endlocal
