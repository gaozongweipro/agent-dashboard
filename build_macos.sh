#!/bin/bash
# ============================================================
# AI Model Monitor - macOS 构建脚本
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo "============================================"
echo " AI Model Monitor - macOS Build"
echo "============================================"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python3 未安装"
    echo "  安装: brew install python3"
    exit 1
fi

PYTHON=$(command -v python3)
echo "Python: $($PYTHON --version)"

# 检查/创建虚拟环境
if [ ! -d ".venv" ]; then
    echo "[1/5] 创建虚拟环境..."
    $PYTHON -m venv .venv
fi

# 激活虚拟环境
echo "[2/5] 激活虚拟环境..."
source .venv/bin/activate

# 安装依赖
echo "[3/5] 安装依赖..."
pip install --upgrade pip -q
pip install -r requirements.txt -q
pip install pyinstaller -q

# 检查 assets
mkdir -p assets
if [ ! -f "assets/icon.icns" ]; then
    echo "[INFO] 未找到 assets/icon.icns，将使用默认图标"
fi

# 构建
echo "[4/5] 构建应用包..."
echo ""
pyinstaller ai_model_monitor.spec --noconfirm

echo ""
echo "[5/5] 构建完成！"
echo ""

# 检查架构
ARCH=$(uname -m)
if [ "$ARCH" = "arm64" ]; then
    APP_PATH="dist/AI Model Monitor.app"
else
    APP_PATH="dist/AI Model Monitor.app"
fi

echo "============================================"
echo "  输出: $APP_PATH"
echo "============================================"
echo ""

# 询问启动
read -p "是否启动测试? (y/n): " LAUNCH
if [ "$LAUNCH" = "y" ] || [ "$LAUNCH" = "Y" ]; then
    open "$APP_PATH"
fi
