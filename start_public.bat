@echo off
setlocal enabledelayedexpansion

REM 智慧校园考勤系统 - 公网隧道启动脚本
REM 每次启动会输出公网地址，把这个地址发给别人即可访问

REM 先启动Flask
echo Starting Flask app...
start /B "" "C:\Users\回不去的感觉\AppData\Local\Programs\Python\Python313\python.exe" "D:\py\attendance_system\app.py"
timeout /t 3 /nobreak >nul

REM 启动公网隧道
echo Starting public tunnel...
echo ========================================
echo 公网访问地址（发给你的同学）：
"C:\Windows\System32\openssh\ssh.exe" -o StrictHostKeyChecking=no -o ServerAliveInterval=30 -R 80:localhost:5000 serveo.net
echo ========================================
echo 按 Ctrl+C 停止服务
pause
