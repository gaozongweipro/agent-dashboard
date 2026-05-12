#!/usr/bin/env python3
"""AI Model Monitor - Backend Server
提供配置管理和余额查询API
"""

import json
import os
import time
import urllib.request
import urllib.error
import ssl
from http.server import HTTPServer, SimpleHTTPRequestHandler
from threading import Lock
from datetime import datetime

# ============================================================
# 配置管理
# ============================================================

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
config_lock = Lock()

def load_config():
    with config_lock:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"platforms": {}, "settings": {"auto_refresh_interval": 300, "theme": "dark"}}

def save_config(cfg):
    with config_lock:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)

# ============================================================
# API 查询模块
# ============================================================

ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

def http_get(url, headers, timeout=15):
    """通用 HTTP GET 请求"""
    req = urllib.request.Request(url, headers=headers)
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ssl_ctx)
        data = resp.read().decode("utf-8")
        return json.loads(data), resp.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return {"error": e.reason, "status": e.code, "body": body}, e.code
    except Exception as e:
        return {"error": str(e)}, 0

def http_post(url, data, headers, timeout=15):
    """通用 HTTP POST 请求"""
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ssl_ctx)
        result = resp.read().decode("utf-8")
        return json.loads(result), resp.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        return {"error": e.reason, "status": e.code, "body": body}, e.code
    except Exception as e:
        return {"error": str(e)}, 0


# --- DeepSeek ---
def query_deepseek(api_key):
    url = "https://api.deepseek.com/user/balance"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200 and "balance_infos" in data:
        info = data["balance_infos"][0] if data["balance_infos"] else {}
        return {
            "success": True,
            "balance": info.get("total_balance", 0),
            "currency": info.get("currency", "CNY"),
            "granted_balance": info.get("granted_balance", 0),
            "topped_up_balance": info.get("topped_up_balance", 0),
            "is_available": data.get("is_available", False),
            "raw": data
        }
    return {"success": False, "error": data.get("error", "查询失败"), "raw": data}

# --- Kimi (Moonshot) ---
def query_kimi(api_key):
    url = "https://api.moonshot.cn/v1/users/me/balance"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200 and data.get("status") == "success":
        d = data.get("data", {})
        return {
            "success": True,
            "balance": d.get("available_balance", 0),
            "voucher_balance": d.get("voucher_balance", 0),
            "cash_balance": d.get("cash_balance", 0),
            "currency": "CNY",
            "raw": data
        }
    return {"success": False, "error": data.get("error", data.get("message", "查询失败")), "raw": data}

# --- GLM (ZhipuAI) ---
def query_glm(api_key):
    # 尝试多个已发现的端点
    endpoints = [
        "https://open.bigmodel.cn/api/paas/v4/user/balance",
        "https://open.bigmodel.cn/api/paas/v4/balance",
    ]
    for url in endpoints:
        data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
        if code == 200 and "error" not in data:
            balance = data.get("balance", data.get("total_balance", data.get("available_balance", 0)))
            return {
                "success": True,
                "balance": balance,
                "currency": "CNY",
                "endpoint_used": url,
                "raw": data
            }
    
    # 尝试用用户信息端点获取部分信息
    user_url = "https://open.bigmodel.cn/api/paas/v4/user/info"
    data, code = http_get(user_url, {"Authorization": f"Bearer {api_key}"})
    if code == 200:
        return {
            "success": True,
            "balance": "需通过控制台查看",
            "currency": "CNY",
            "user_info": data,
            "note": "智谱AI无公开余额API，请查看控制台",
            "raw": data
        }
    
    return {
        "success": False,
        "error": "智谱AI无公开余额查询API，请通过控制台查看",
        "note": "智谱AI余额需登录 https://bigmodel.cn/finance/overview 查看",
        "raw": data
    }

# --- MiMo (Pay-as-you-go) ---
def query_mimo(api_key):
    # MiMo 无余额API，验证Key有效性
    url = "https://api.xiaomimimo.com/v1/models"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200:
        return {
            "success": True,
            "balance": "无API，请查看控制台",
            "currency": "CNY",
            "key_valid": True,
            "models": [m.get("id", "") for m in data.get("data", [])],
            "note": "小米MiMo无余额查询API，请通过控制台查看",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "Key无效或查询失败"),
        "key_valid": False,
        "raw": data
    }

# --- MiMo Token Plan ---
def query_mimo_token_plan(api_key):
    url = "https://token-plan-cn.xiaomimimo.com/v1/models"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200:
        return {
            "success": True,
            "balance": "无API，请查看控制台",
            "currency": "CNY",
            "key_valid": True,
            "note": "MiMo Token Plan无余额查询API，请通过控制台查看",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "Key无效或查询失败"),
        "key_valid": False,
        "raw": data
    }

# --- MiniMax ---
def query_minimax(api_key):
    url = "https://api.minimax.chat/v1/models"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200:
        return {
            "success": True,
            "balance": "无API，请查看控制台",
            "currency": "CNY",
            "key_valid": True,
            "note": "MiniMax无余额查询API，请通过控制台查看",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "Key无效或查询失败"),
        "key_valid": False,
        "raw": data
    }


QUERY_MAP = {
    "deepseek": query_deepseek,
    "kimi": query_kimi,
    "glm": query_glm,
    "mimo": query_mimo,
    "mimo_token_plan": query_mimo_token_plan,
    "minimax": query_minimax,
}

# ============================================================
# HTTP Server
# ============================================================

class MonitorHandler(SimpleHTTPRequestHandler):
    """处理API请求和静态文件"""

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            super().log_message(fmt, *args)

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self._serve_file("index.html", "text/html")
        elif self.path == "/style.css":
            self._serve_file("style.css", "text/css")
        elif self.path == "/app.js":
            self._serve_file("app.js", "application/javascript")
        elif self.path == "/api/config":
            self._json_response(load_config())
        elif self.path == "/api/balance":
            self._handle_balance_query()
        elif self.path == "/api/check-all":
            self._handle_check_all()
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/config":
            self._handle_save_config()
        elif self.path == "/api/config/platform":
            self._handle_save_platform()
        elif self.path == "/api/config/platform/delete":
            self._handle_delete_platform()
        elif self.path == "/api/balance/check":
            self._handle_check_platform()
        else:
            self.send_error(404)

    def _serve_file(self, filename, content_type):
        filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(content.encode("utf-8"))
        else:
            self.send_error(404, f"{filename} not found")

    def _json_response(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > 0:
            return json.loads(self.rfile.read(length))
        return {}

    def _handle_save_config(self):
        body = self._read_body()
        cfg = load_config()
        if "settings" in body:
            cfg["settings"].update(body["settings"])
        if "platforms" in body:
            for pid, pdata in body["platforms"].items():
                if pid in cfg["platforms"]:
                    cfg["platforms"][pid].update(pdata)
                else:
                    cfg["platforms"][pid] = pdata
        save_config(cfg)
        self._json_response({"success": True, "message": "配置已保存"})

    def _handle_save_platform(self):
        body = self._read_body()
        pid = body.get("id")
        if not pid:
            self._json_response({"success": False, "error": "缺少平台ID"}, 400)
            return
        cfg = load_config()
        if pid not in cfg["platforms"]:
            # 新增平台
            cfg["platforms"][pid] = {
                "name": body.get("name", pid),
                "enabled": True,
                "api_key": body.get("api_key", ""),
                "base_url": body.get("base_url", ""),
                "icon": body.get("icon", "⚪"),
                "description": body.get("description", ""),
                "balance_endpoint": body.get("balance_endpoint", ""),
                "docs_url": body.get("docs_url", ""),
                "console_url": body.get("console_url", ""),
            }
        else:
            cfg["platforms"][pid].update({
                "name": body.get("name", cfg["platforms"][pid].get("name")),
                "enabled": body.get("enabled", cfg["platforms"][pid].get("enabled", True)),
                "api_key": body.get("api_key", cfg["platforms"][pid].get("api_key", "")),
                "base_url": body.get("base_url", cfg["platforms"][pid].get("base_url", "")),
                "icon": body.get("icon", cfg["platforms"][pid].get("icon", "⚪")),
                "description": body.get("description", cfg["platforms"][pid].get("description", "")),
            })
        save_config(cfg)
        self._json_response({"success": True, "message": f"平台 {pid} 配置已保存"})

    def _handle_delete_platform(self):
        body = self._read_body()
        pid = body.get("id")
        if not pid:
            self._json_response({"success": False, "error": "缺少平台ID"}, 400)
            return
        cfg = load_config()
        if pid in cfg["platforms"]:
            del cfg["platforms"][pid]
            save_config(cfg)
            self._json_response({"success": True, "message": f"平台 {pid} 已删除"})
        else:
            self._json_response({"success": False, "error": f"平台 {pid} 不存在"}, 404)

    def _handle_check_platform(self):
        body = self._read_body()
        pid = body.get("platform_id")
        if not pid:
            self._json_response({"success": False, "error": "缺少平台ID"}, 400)
            return
        cfg = load_config()
        platform = cfg["platforms"].get(pid)
        if not platform:
            self._json_response({"success": False, "error": f"平台 {pid} 未配置"}, 404)
            return
        api_key = platform.get("api_key", "")
        if not api_key:
            self._json_response({"success": False, "error": "未配置API Key", "needs_key": True})
            return
        query_fn = QUERY_MAP.get(pid)
        if not query_fn:
            self._json_response({"success": False, "error": f"不支持的平台: {pid}"})
            return
        
        result = query_fn(api_key)
        result["platform_id"] = pid
        result["platform_name"] = platform.get("name", pid)
        result["timestamp"] = datetime.now().isoformat()
        self._json_response(result)

    def _handle_balance_query(self):
        from urllib.parse import urlparse, parse_qs
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        pid = params.get("platform_id", [None])[0]
        if pid:
            self._handle_check_platform_body({"platform_id": pid})
        else:
            self._json_response({"error": "需要指定 platform_id"}, 400)

    def _handle_check_all(self):
        cfg = load_config()
        results = []
        for pid, platform in cfg["platforms"].items():
            if not platform.get("enabled", False):
                continue
            api_key = platform.get("api_key", "")
            if not api_key:
                results.append({
                    "platform_id": pid,
                    "platform_name": platform.get("name", pid),
                    "success": False,
                    "error": "未配置API Key",
                    "needs_key": True
                })
                continue
            query_fn = QUERY_MAP.get(pid)
            if not query_fn:
                results.append({
                    "platform_id": pid,
                    "platform_name": platform.get("name", pid),
                    "success": False,
                    "error": f"不支持的平台: {pid}"
                })
                continue
            result = query_fn(api_key)
            result["platform_id"] = pid
            result["platform_name"] = platform.get("name", pid)
            result["timestamp"] = datetime.now().isoformat()
            results.append(result)
        
        self._json_response({"results": results, "timestamp": datetime.now().isoformat()})


def main():
    port = int(os.environ.get("PORT", 9120))
    server = HTTPServer(("0.0.0.0", port), MonitorHandler)
    print(f"🚀 AI Model Monitor Server running on http://0.0.0.0:{port}")
    print(f"📊 Dashboard: http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n⛔ Server stopped")
        server.server_close()

if __name__ == "__main__":
    main()
