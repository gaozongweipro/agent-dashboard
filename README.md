# AI Model Monitor - 模型余额监控

<p align="center">
  <img src="assets/icon.png" width="128" alt="AI Model Monitor Logo">
</p>

<p align="center">
  <strong>跨平台 AI 模型余额监控桌面应用</strong><br>
  支持 DeepSeek · Kimi · GLM (智谱) · MiMo · MiMo Token Plan · MiniMax
</p>

---

## ✨ 功能特性

| 功能 | 说明 |
|------|------|
| 🖥️ **跨平台** | Windows / macOS / Linux 原生运行 |
| 📊 **余额监控** | 实时查询各平台 API 余额 |
| 🔐 **安全管理** | API Key 加密存储，导出时自动脱敏 |
| 🔄 **自动刷新** | 可配置间隔自动检测余额变化 |
| 🌙 **深色主题** | 现代深色 UI 设计 |
| ⚡ **快速配置** | 预设平台模板，一键填充 |
| 📦 **独立分发** | PyInstaller 打包，无需安装 Python |
| 🌐 **双模式** | GUI 桌面应用 / 浏览器模式自动降级 |

## 📋 支持平台

| 平台 | 余额查询 | API 验证 | 控制台 |
|------|---------|---------|--------|
| DeepSeek | ✅ 实时余额 | ✅ | [充值](https://platform.deepseek.com/settings/top-up) |
| Kimi (Moonshot) | ✅ 实时余额 | ✅ | [余额](https://platform.moonshot.cn/console/balance) |
| GLM (智谱AI) | ⚠️ 内部API | ✅ | [控制台](https://bigmodel.cn/usercenter/proj-mgmt/apikeys) |
| MiMo (小米) | ❌ 无API | ✅ Key验证 | [余额](https://platform.xiaomimimo.com/#/console/balance) |
| MiMo Token Plan | ❌ 无API | ✅ Key验证 | [余额](https://platform.xiaomimimo.com/#/console/balance) |
| MiniMax | ❌ 无API | ✅ Key验证 | [余额](https://platform.minimaxi.com/user-center/payment/balance) |

## 🚀 快速开始

### 方式一：直接运行（需要 Python）

```bash
# 1. 克隆项目
git clone <repo-url>
cd ai-model-monitor

# 2. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows

# 3. 安装依赖
pip install -r requirements.txt

# 4. 启动
python main.py              # GUI 模式（需要 pywebview）
python main.py --browser    # 浏览器模式（无需 pywebview）
```

### 方式二：构建独立应用

```bash
# 生成图标（可选）
pip install Pillow
python generate_icons.py

# Windows
build_windows.bat

# macOS
chmod +x build_macos.sh
./build_macos.sh

# Linux
chmod +x build_linux.sh
./build_linux.sh
```

构建产物在 `dist/` 目录。

## 📁 项目结构

```
ai-model-monitor/
├── main.py                     # 启动入口
├── gui.py                      # GUI 应用类 (pywebview)
├── server.py                   # 后端 API 服务
├── index.html                  # 前端页面
├── style.css                   # 样式
├── app.js                      # 前端逻辑
├── config.json                 # 配置文件
├── requirements.txt            # Python 依赖
├── ai_model_monitor.spec       # PyInstaller 配置
├── generate_icons.py           # 图标生成脚本
├── build_windows.bat           # Windows 构建
├── build_macos.sh              # macOS 构建
├── build_linux.sh              # Linux 构建
├── assets/                     # 图标资源
│   ├── icon.ico
│   ├── icon.icns
│   └── icon.png
└── README.md
```

## 🔧 使用说明

### 首次使用

1. 启动应用 → 看到空状态页面
2. 点击 **「➕ 添加平台」** → 选择预设平台
3. 输入 API Key → 点击 **保存**
4. 自动开始检测余额

### 日常使用

- **刷新全部**: 点击右上角 🔄 按钮
- **单平台检测**: 卡片右下角 🔍 按钮
- **自动刷新**: 设置中配置间隔（默认5分钟）
- **控制台跳转**: 点击卡片底部的「控制台」链接

### 配置导出

设置 → 导出配置 → API Key 自动脱敏后下载

## 🛠️ 技术栈

- **GUI 框架**: pywebview (原生系统 Webview)
- **后端**: Python http.server (内嵌)
- **前端**: 纯 HTML/CSS/JS (无框架依赖)
- **打包**: PyInstaller
- **Python**: 3.9+

## 📝 开发

```bash
# 开发模式（浏览器）
python main.py --browser

# 后端单独运行
python server.py  # 默认端口 9120
```

## 📄 License

MIT
