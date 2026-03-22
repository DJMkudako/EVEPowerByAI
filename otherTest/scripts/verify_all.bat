@echo off
chcp 65001 >nul
echo ================================================================================
echo EVE AI 环境验证工具
echo ================================================================================
echo.

echo [1/4] 验证 Python 核心包...
echo.

python -c "import cv2; print('✅ OpenCV:', cv2.__version__)"
python -c "import pyautogui; print('✅ PyAutoGUI OK')"
python -c "import win32gui; print('✅ PyWin32 OK')"
python -c "from PIL import Image; print('✅ Pillow OK')"
python -c "import transitions; print('✅ Transitions OK')"
python -c "import flask; print('✅ Flask OK')"
python -c "import redis; print('✅ Redis-py:', redis.__version__)"
python -c "import json_logic; print('✅ JSON Logic OK')"
python -c "import psutil; print('✅ PSUtil OK')"
python -c "import requests; print('✅ Requests:', requests.__version__)"

echo.
echo [2/4] 验证 Redis 服务器连接...
echo.

redis-cli ping
if %errorlevel% equ 0 (
    echo ✅ Redis 服务器运行正常
) else (
    echo ⚠️  Redis 服务器未运行或未安装
    echo.
    echo 安装指南:
    echo   方法 1: choco install redis-64 -y
    echo   方法 2: 下载 https://github.com/microsoftarchive/redis/releases
    echo          安装 Redis-x64-3.0.504.msi
    echo.
    echo 启动命令：redis-server --service-start
)

echo.
echo [3/4] 验证 LM Studio API...
echo.

curl -s http://localhost:1234/v1/models >nul 2>&1
if %errorlevel% equ 0 (
    echo ✅ LM Studio API 可访问
    curl -s http://localhost:1234/v1/models | python -m json.tool
) else (
    echo ⚠️  LM Studio 未运行或 API 不可达
    echo.
    echo 启动指南:
    echo   1. 打开 LM Studio
    echo   2. 加载模型：Qwen3-VL-2B-Instruct-GGUF
    echo   3. 开启 Local Server（默认端口 1234）
)

echo.
echo [4/4] 检测模拟器窗口...
echo.

python -c "import win32gui; windows = []; win32gui.EnumWindows(lambda h, w: w.append((h, win32gui.GetWindowText(h))) if win32gui.IsWindowVisible(h) and win32gui.GetWindowText(h) else None, windows); sims = [t for t in windows if 'mumu' in t[1].lower() or '模拟器' in t[1] or 'eve' in t[1].lower()]; print('✅ 检测到 %d 个窗口:' %% len(sims)); [print('   - ' + t[1]) for t in sims]" 2>nul
if %errorlevel% neq 0 (
    echo ⚠️  未检测到模拟器窗口
    echo.
    echo 请确保:
    echo   - MuMu 模拟器已启动，或
    echo   - EVE Online 客户端窗口已打开
)

echo.
echo ================================================================================
echo 验证完成!
echo ================================================================================
echo.
echo 完整环境配置请查看：环境配置.txt
echo.
pause
