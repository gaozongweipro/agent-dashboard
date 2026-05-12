#!/usr/bin/env python3
"""
AI Model Monitor - 启动入口
双模式：GUI桌面应用 / 浏览器模式
"""

import sys
import os

# 确保工作目录正确
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 导入 GUI 模块
from gui import main

if __name__ == '__main__':
    main()
