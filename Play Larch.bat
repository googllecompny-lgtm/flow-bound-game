@echo off
rem Double-click to play. Starts the finished version when there is one, and the version in Unreal otherwise.
set "GAME=%~dp0Game\Larch\Saved\Package\Windows\Larch.exe"
if exist "%GAME%" (
  start "" "%GAME%"
) else (
  powershell -ExecutionPolicy Bypass -File "%~dp0tools\larch\larch.ps1" play
  pause
)
