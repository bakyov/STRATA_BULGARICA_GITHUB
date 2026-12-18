@echo off
cd /d "%~dp0"
echo STRATA BULGARICA - Local demonstration
py -3 setup.py demo
if errorlevel 1 pause
