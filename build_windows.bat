@echo off
REM ============================================================
REM AI Model Monitor - Windows 构建脚本
REM ============================================================
setlocal enabledelayedexpansion

echo.
echo ============================================
echo  AI Model Monitor - Windows Build
echo ============================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 未安装或不在 PATH 中
    pause
    exit /b 1
)

REM 检查/创建虚拟环境
if not exist ".venv" (
    echo [1/5] 创建虚拟环境...
    python -m venv .venv
)

REM 激活虚拟环境
echo [2/5] 激活虚拟环境...
call .venv\Scripts\activate.bat

REM 安装依赖
echo [3/5] 安装依赖...
pip install --upgrade pip -q
pip install -r requirements.txt -q
pip install pyinstaller -q

REM 检查 assets 目录
if not exist "assets" mkdir assets
if not exist "assets\icon.ico" (
    echo [INFO] 未找到 assets\icon.ico，将使用默认图标
)

REM 构建
echo [4/5] 构建可执行文件...
echo.
pyinstaller ai_model_monitor.spec --noconfirm

if errorlevel 1 (
    echo.
    echo [ERROR] 构建失败！
    pause
    exit /b 1
)

echo.
echo [5/5] 构建完成！
echo.
echo ============================================
echo  输出目录: dist\AI Model Monitor\
echo  可执行文件: dist\AI Model Monitor\AI Model Monitor.exe
echo ============================================
echo.

REM 询问是否启动
set /p "LAUNCH=是否启动测试? (y/n): "
if /i "%LAUNCH%"=="y" (
    start "" "dist\AI Model Monitor\AI Model Monitor.exe"
)

pause
