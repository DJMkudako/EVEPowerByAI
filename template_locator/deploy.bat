@echo off
chcp 65001 >nul
echo ========================================
echo   EVE AI 红白报警工具 - 部署脚本
echo ========================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.9+
    pause
    exit /b 1
)

echo [1/4] 检查 Python 版本...
python --version
echo.

:: 安装依赖
echo [2/4] 安装依赖...
pip install -r requirements.txt
if errorlevel 1 (
    echo [错误] 依赖安装失败
    pause
    exit /b 1
)
echo [成功] 依赖安装完成
echo.

:: 创建配置
echo [3/4] 检查配置文件...
if not exist gui_config.json (
    copy config.example.json gui_config.json
    echo [成功] 已创建默认配置文件
) else (
    echo [提示] 配置文件已存在，跳过
)
echo.

:: 创建目录
echo [4/4] 创建必要目录...
if not exist templates mkdir templates
if not exist match_results mkdir match_results
echo [成功] 目录创建完成
echo.

echo ========================================
echo   部署完成！
echo ========================================
echo.
echo 使用方法:
echo   1. 将模板图片放入 templates/ 目录
echo   2. 双击运行: eve红白报警工具.bat
echo.
pause
