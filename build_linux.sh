#!/bin/bash
# ============================================================
# AI Model Monitor - Linux 构建脚本
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo "============================================"
echo " AI Model Monitor - Linux Build"
echo "============================================"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python3 未安装"
    echo "  Ubuntu/Debian: sudo apt install python3 python3-venv"
    echo "  Fedora: sudo dnf install python3"
    exit 1
fi

PYTHON=$(command -v python3)
echo "Python: $($PYTHON --version)"

# 安装系统依赖（pywebview 在 Linux 上需要 GTK 或 Qt）
echo "[*] 检查系统依赖..."

if command -v apt &> /dev/null; then
    # Debian/Ubuntu
    echo "  检测到 APT 包管理器"
    if ! dpkg -l | grep -q python3-gi 2>/dev/null; then
        echo "  [提示] 可能需要安装: sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.0"
    fi
elif command -v dnf &> /dev/null; then
    # Fedora
    echo "  检测到 DNF 包管理器"
    echo "  [提示] 可能需要安装: sudo dnf install python3-gobject gtk3 webkit2gtk3"
elif command -v pacman &> /dev/null; then
    # Arch
    echo "  检测到 pacman 包管理器"
    echo "  [提示] 可能需要安装: sudo pacman -S python-gobject gtk3 webkit2gtk"
fi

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
if [ ! -f "assets/icon.png" ]; then
    echo "[INFO] 未找到 assets/icon.png，将使用默认图标"
fi

# 构建
echo "[4/5] 构建可执行文件..."
echo ""
pyinstaller ai_model_monitor.spec --noconfirm

echo ""
echo "[5/5] 构建完成！"
echo ""
echo "============================================"
echo "  输出目录: dist/AI Model Monitor/"
echo "  可执行文件: dist/AI Model Monitor/AI Model Monitor"
echo "============================================"
echo ""

# 创建桌面快捷方式（可选）
read -p "是否创建桌面快捷方式? (y/n): " CREATE_LINK
if [ "$CREATE_LINK" = "y" ] || [ "$CREATE_LINK" = "Y" ]; then
    DESKTOP_DIR="${XDG_DESKTOP_DIR:-$HOME/Desktop}"
    cat > "$DESKTOP_DIR/ai-model-monitor.desktop" << EOF
[Desktop Entry]
Name=AI Model Monitor
Comment=多平台模型余额监控
Exec=$(pwd)/dist/AI Model Monitor/AI Model Monitor
Path=$(pwd)/dist/AI Model Monitor/
Icon=$(pwd)/assets/icon.png
Terminal=false
Type=Application
Categories=Utility;Development;
EOF
    chmod +x "$DESKTOP_DIR/ai-model-monitor.desktop"
    echo "✅ 快捷方式已创建: $DESKTOP_DIR/ai-model-monitor.desktop"
fi

# 询问启动
read -p "是否启动测试? (y/n): " LAUNCH
if [ "$LAUNCH" = "y" ] || [ "$LAUNCH" = "Y" ]; then
    ./dist/AI\ Model\ Monitor/AI\ Model\ Monitor &
fi
