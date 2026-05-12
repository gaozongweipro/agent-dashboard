# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec 文件 - AI Model Monitor
用于打包为独立可执行文件

使用方法:
  pyinstaller ai_model_monitor.spec
"""

import os
import sys
import platform

block_cipher = None
app_name = 'AI Model Monitor'

# ============================================================
# 平台特定配置
# ============================================================
if sys.platform == 'win32':
    icon_file = 'assets/icon.ico'
    console = False
    target_arch = None
elif sys.platform == 'darwin':
    icon_file = 'assets/icon.icns'
    console = False
    target_arch = 'universal2'  # 支持 Intel + Apple Silicon
else:
    icon_file = 'assets/icon.png'
    console = False
    target_arch = None

# 确保图标存在
if not os.path.exists(icon_file):
    icon_file = None

# ============================================================
# Analysis
# ============================================================
a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('server.py', '.'),
        ('index.html', '.'),
        ('style.css', '.'),
        ('app.js', '.'),
        ('config.json', '.'),
    ],
    hiddenimports=[
        'webview',
        'webview.platforms',
        'http.server',
        'json',
        'threading',
        'urllib.request',
        'ssl',
        'importlib.util',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
        'PIL',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ============================================================
# PYZ (Python ZIP archive)
# ============================================================
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ============================================================
# EXE
# ============================================================
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=app_name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=console,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=target_arch,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)

# ============================================================
# COLLECT
# ============================================================
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=app_name,
)

# ============================================================
# macOS APP Bundle (可选)
# ============================================================
if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name=f'{app_name}.app',
        icon=icon_file if icon_file else None,
        bundle_identifier='com.aimodelmonitor.app',
        info_plist={
            'CFBundleDisplayName': app_name,
            'CFBundleShortVersionString': '1.0.0',
            'CFBundleVersion': '1.0.0',
            'NSHighResolutionCapable': True,
            'NSRequiresAquaSystemAppearance': False,  # 支持深色模式
        },
    )
