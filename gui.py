#!/usr/bin/env python3
"""
AI Model Monitor - GUI Application
跨平台桌面应用，使用 pywebview 包装 Web 前端
"""

import sys
import os
import json
import time
import signal
import webbrowser
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

# ============================================================
# 路径工具
# ============================================================

def get_app_dir():
    """获取应用根目录（支持 PyInstaller 打包）"""
    if getattr(sys, '_MEIPASS', None):
        return Path(sys._MEIPASS)
    return Path(os.path.dirname(os.path.abspath(__file__)))

def get_data_dir():
    """获取用户数据目录（配置存储）"""
    if sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share'))
    
    data_dir = base / 'AIModelMonitor'
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir

def get_resource_path(filename):
    """获取资源文件路径"""
    return str(get_app_dir() / filename)

# ============================================================
# 内嵌服务（从 server.py 导入核心逻辑）
# ============================================================

# 将 app 目录加入 path 以导入 server 模块
app_dir = str(get_app_dir())
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)

# 延迟导入 server 模块
_server_module = None

def _import_server():
    global _server_module
    if _server_module is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "server", 
            os.path.join(app_dir, "server.py")
        )
        _server_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_server_module)
    return _server_module

# ============================================================
# HTTP Server（后台线程）
# ============================================================

class AppHTTPServer:
    """管理后台 HTTP 服务"""
    
    def __init__(self, port=0):
        self.port = port
        self.server = None
        self.actual_port = port
        self._thread = None
        
    def start(self):
        """启动 HTTP 服务"""
        server_mod = _import_server()
        
        # 配置存储使用用户数据目录
        data_dir = get_data_dir()
        config_path = str(data_dir / "config.json")
        server_mod.CONFIG_PATH = config_path
        
        # 也复制默认配置（如果不存在）
        default_config = get_app_dir() / "config.json"
        if not Path(config_path).exists() and default_config.exists():
            import shutil
            shutil.copy2(str(default_config), config_path)
        
        # 找一个可用端口
        import socket
        sock = socket.socket()
        sock.bind(('', self.port))
        self.actual_port = sock.getsockname()[1]
        sock.close()
        
        self.server = HTTPServer(('127.0.0.1', self.actual_port), server_mod.MonitorHandler)
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()
        
    def stop(self):
        """停止 HTTP 服务"""
        if self.server:
            self.server.shutdown()
            self.server = None
            
    def get_url(self):
        """获取服务 URL"""
        return f"http://127.0.0.1:{self.actual_port}"

# ============================================================
# GUI 应用
# ============================================================

class AIMonitorApp:
    """主应用类"""
    
    def __init__(self):
        self.http_server = None
        self.window = None
        self.tray_icon = None
        self._minimized_to_tray = False
        
    def run(self):
        """启动应用"""
        # 注册信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        
        print("🚀 AI Model Monitor 启动中...")
        print(f"📁 数据目录: {get_data_dir()}")
        
        # 启动 HTTP 服务
        self.http_server = AppHTTPServer(port=0)
        self.http_server.start()
        print(f"🌐 服务运行在: {self.http_server.get_url()}")
        
        # 创建 GUI 窗口
        self._create_window()
        
    def _create_window(self):
        """创建 pywebview 窗口"""
        import webview
        
        # 窗口关闭回调
        def on_closed():
            print("👋 应用关闭")
            self.http_server.stop()
            
        def on_closing():
            # 最小化到系统托盘
            return True  # 阻止关闭，由托盘图标管理
        
        # 创建窗口
        self.window = webview.create_window(
            title='AI Model Monitor - 模型余额监控',
            url=self.http_server.get_url(),
            width=1280,
            height=800,
            min_size=(900, 600),
            background_color='#0f1117',
            text_select=True,
            on_top=False,
        )
        
        # 注册事件
        self.window.events.closed += on_closed
        self.window.events.closing += on_closing
        
        # 启动（阻塞）
        start_args = {}
        if sys.platform == 'linux':
            start_args['gui'] = 'gtk'  # Linux 上 gtk 更稳定
        
        webview.start(**start_args)
        
    def _signal_handler(self, sig, frame):
        """处理系统信号"""
        print("\n⚡ 收到终止信号")
        self.http_server.stop()
        sys.exit(0)

# ============================================================
# 独立运行入口（无需 pywebview 的降级模式）
# ============================================================

def run_browser_mode():
    """浏览器模式 - 不使用 pywebview"""
    print("🚀 AI Model Monitor 启动中 (浏览器模式)...")
    
    http_server = AppHTTPServer(port=9120)
    http_server.start()
    
    url = http_server.get_url()
    print(f"🌐 服务运行在: {url}")
    print(f"📊 请在浏览器中打开: {url}")
    print("按 Ctrl+C 停止服务")
    
    # 自动打开浏览器
    webbrowser.open(url)
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n👋 服务已停止")
        http_server.stop()

# ============================================================
# 主入口
# ============================================================

def main():
    """主入口函数"""
    # 检查是否有 --browser 参数或无 GUI 环境
    if '--browser' in sys.argv or not os.environ.get('DISPLAY') and sys.platform == 'linux':
        run_browser_mode()
        return
    
    # 检查是否安装了 pywebview
    try:
        import webview
        app = AIMonitorApp()
        app.run()
    except ImportError:
        print("⚠️ 未安装 pywebview，降级为浏览器模式")
        print("💡 安装 pywebview: pip install pywebview")
        run_browser_mode()
    except Exception as e:
        print(f"❌ GUI 启动失败: {e}")
        print("💡 降级为浏览器模式")
        run_browser_mode()

if __name__ == '__main__':
    main()
