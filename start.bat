@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem 결제가 필요한 일이 아니면 묻지 않고 진행. 허가를 매번 받으려면 auto 를 default 로 바꾼다.
set HIGSMAKE_MODE=auto
start "" http://localhost:8772
python server.py
