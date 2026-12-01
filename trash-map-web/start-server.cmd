@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist dist\index.html call npm.cmd run build
node server\index.js >> server\server.log 2>&1
