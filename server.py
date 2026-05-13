#!/usr/bin/env python3
"""AI Model Monitor - Backend Server
提供配置管理、余额查询、用量追踪API
"""

import json
import os
import re
import time
import urllib.request
import urllib.error
import ssl
import csv
import io
from http.server import HTTPServer, SimpleHTTPRequestHandler
from threading import Lock
from datetime import datetime, timedelta
from collections import defaultdict

# ============================================================
# 配置管理
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
USAGE_LOG_PATH = os.path.join(BASE_DIR, "usage_log.json")
config_lock = Lock()
usage_lock = Lock()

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
# 用量追踪模块
# ============================================================

def load_usage_log():
    with usage_lock:
        if os.path.exists(USAGE_LOG_PATH):
            with open(USAGE_LOG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"records": [], "daily_stats": {}, "platform_stats": {}}

def save_usage_log(data):
    with usage_lock:
        with open(USAGE_LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

def add_usage_record(record):
    log = load_usage_log()
    record["timestamp"] = datetime.now().isoformat()
    record["date"] = datetime.now().strftime("%Y-%m-%d")
    record["hour"] = datetime.now().strftime("%H:00")
    log["records"].append(record)

    date = record["date"]
    if date not in log["daily_stats"]:
        log["daily_stats"][date] = {
            "total_requests": 0, "total_input_tokens": 0,
            "total_output_tokens": 0, "total_cost": 0, "platforms": {}
        }
    ds = log["daily_stats"][date]
    ds["total_requests"] += 1
    ds["total_input_tokens"] += record.get("input_tokens", 0)
    ds["total_output_tokens"] += record.get("output_tokens", 0)
    ds["total_cost"] += record.get("cost", 0)

    pid = record.get("platform", "unknown")
    if pid not in ds["platforms"]:
        ds["platforms"][pid] = {"requests": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0}
    dsp = ds["platforms"][pid]
    dsp["requests"] += 1
    dsp["input_tokens"] += record.get("input_tokens", 0)
    dsp["output_tokens"] += record.get("output_tokens", 0)
    dsp["cost"] += record.get("cost", 0)

    if pid not in log["platform_stats"]:
        log["platform_stats"][pid] = {
            "total_requests": 0, "total_input_tokens": 0,
            "total_output_tokens": 0, "total_cost": 0, "models": {}
        }
    ps = log["platform_stats"][pid]
    ps["total_requests"] += 1
    ps["total_input_tokens"] += record.get("input_tokens", 0)
    ps["total_output_tokens"] += record.get("output_tokens", 0)
    ps["total_cost"] += record.get("cost", 0)

    model = record.get("model", "unknown")
    if model not in ps["models"]:
        ps["models"][model] = {"requests": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0}
    psm = ps["models"][model]
    psm["requests"] += 1
    psm["input_tokens"] += record.get("input_tokens", 0)
    psm["output_tokens"] += record.get("output_tokens", 0)
    psm["cost"] += record.get("cost", 0)

    cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    log["records"] = [r for r in log["records"] if r.get("date", "") >= cutoff]
    old_dates = [d for d in log["daily_stats"] if d < cutoff]
    for d in old_dates:
        del log["daily_stats"][d]
    save_usage_log(log)
    return record

def get_usage_summary(days=7):
    log = load_usage_log()
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    summary = {
        "period_days": days,
        "total_requests": 0, "total_input_tokens": 0,
        "total_output_tokens": 0, "total_cost": 0,
        "daily": [], "by_platform": {}, "by_model": {},
        "by_hour": defaultdict(lambda: {"requests": 0, "cost": 0}),
    }
    for date, ds in sorted(log["daily_stats"].items()):
        if date >= cutoff:
            summary["daily"].append({"date": date, **ds})
            summary["total_requests"] += ds["total_requests"]
            summary["total_input_tokens"] += ds["total_input_tokens"]
            summary["total_output_tokens"] += ds["total_output_tokens"]
            summary["total_cost"] += ds["total_cost"]
            for pid, pdata in ds.get("platforms", {}).items():
                if pid not in summary["by_platform"]:
                    summary["by_platform"][pid] = {"requests": 0, "tokens": 0, "cost": 0}
                summary["by_platform"][pid]["requests"] += pdata["requests"]
                summary["by_platform"][pid]["tokens"] += pdata["input_tokens"] + pdata["output_tokens"]
                summary["by_platform"][pid]["cost"] += pdata["cost"]

    for pid, ps in log.get("platform_stats", {}).items():
        for model, ms in ps.get("models", {}).items():
            key = f"{pid}/{model}"
            summary["by_model"][key] = ms

    for r in log["records"]:
        if r.get("date", "") >= cutoff:
            h = r.get("hour", "00:00")
            summary["by_hour"][h]["requests"] += 1
            summary["by_hour"][h]["cost"] += r.get("cost", 0)

    summary["by_hour"] = dict(summary["by_hour"])
    return summary

# ============================================================
# HTTP 工具
# ============================================================

ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

def http_get(url, headers, timeout=15):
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

# ============================================================
# 平台查询函数
# ============================================================

def query_deepseek(api_key):
    """DeepSeek - 通过 Authorization (API Key) 查询余额+用量信息
    
    使用 platform.deepseek.com 的 API（需 Bearer Token）:
    - /api/v0/users/get_user_summary → 充值余额, 月消费
    - /api/v0/usage/cost?month=X&year=Y → 每日消费明细 + 模型统计
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json, text/plain, */*",
    }

    now = datetime.now()
    current_month = now.month
    current_year = now.year
    today_str = now.strftime("%Y-%m-%d")

    # 1. 查询用户摘要（含充值余额、月消费）
    url = "https://platform.deepseek.com/api/v0/users/get_user_summary"
    data, code = http_get(url, headers, timeout=30)

    recharge_balance = 0
    month_cost = 0
    user_name = ""
    email = ""

    if code == 200 and data.get("code") == 0 and data.get("data"):
        resp_data = data["data"]
        normal_wallets = resp_data.get("normal_wallets", [])
        if normal_wallets and isinstance(normal_wallets, list):
            recharge_balance = normal_wallets[0].get("balance", 0)
        monthly_costs = resp_data.get("monthly_costs", [])
        if monthly_costs and isinstance(monthly_costs, list):
            month_cost = monthly_costs[0].get("amount", 0)
        user_name = resp_data.get("name", resp_data.get("username", ""))
        email = resp_data.get("email", "")

    # 2. 查询用量成本（每日消费 + 模型统计）
    usage_url = f"https://platform.deepseek.com/api/v0/usage/cost?month={current_month}&year={current_year}"
    usage_data, usage_code = http_get(usage_url, headers, timeout=30)

    today_cost = 0
    today_requests = 0
    today_tokens = 0
    daily_history = []
    model_stats = {}

    if usage_code == 200 and usage_data.get("code") == 0 and usage_data.get("data"):
        udata = usage_data["data"]

        daily_list = udata.get("daily_costs", udata.get("daily", udata.get("data", [])))
        if isinstance(daily_list, list):
            for day in daily_list:
                date_str = day.get("date", day.get("day", ""))
                cost = day.get("cost", day.get("amount", 0))
                requests = day.get("request_count", day.get("requests", day.get("count", 0)))
                tokens = day.get("token_count", day.get("tokens", day.get("total_tokens", 0)))

                entry = {
                    "date": date_str,
                    "cost": float(cost) if cost else 0,
                    "requests": int(requests) if requests else 0,
                    "tokens": int(tokens) if tokens else 0,
                }
                daily_history.append(entry)

                if date_str == today_str:
                    today_cost = entry["cost"]
                    today_requests = entry["requests"]
                    today_tokens = entry["tokens"]

        model_list = udata.get("model_costs", udata.get("models", udata.get("model_usage", [])))
        if isinstance(model_list, list):
            for m in model_list:
                model_name = m.get("model", m.get("name", ""))
                if model_name:
                    model_stats[model_name] = {
                        "requests": int(m.get("request_count", m.get("requests", 0))),
                        "tokens": int(m.get("token_count", m.get("tokens", 0))),
                        "cost": float(m.get("cost", m.get("amount", 0))),
                    }

    # 如果 get_user_summary 没返回充值余额，尝试从 usage/cost 中获取
    if not recharge_balance and usage_code == 200 and usage_data.get("data"):
        udata2 = usage_data["data"]
        wallets = udata2.get("wallets", udata2.get("normal_wallets", []))
        if wallets and isinstance(wallets, list):
            recharge_balance = wallets[0].get("balance", 0)

    details = {}
    if user_name:
        details["用户名"] = str(user_name)
    if email:
        details["邮箱"] = str(email)
    details["充值余额"] = f"¥{recharge_balance}" if isinstance(recharge_balance, (int, float)) else "N/A"
    details["本月消费"] = f"¥{month_cost}" if isinstance(month_cost, (int, float)) else "N/A"
    details["本日消费"] = f"¥{today_cost}" if today_cost else "¥0.00"
    details["本日请求"] = f"{today_requests:,}" if today_requests else "0"
    details["本日Token"] = f"{today_tokens:,}" if today_tokens else "0"
    details["认证方式"] = "Authorization (API Key)"

    if model_stats:
        for model_name, ms in model_stats.items():
            details[f"模型 {model_name}"] = f"{ms['requests']}次 / {ms['tokens']:,} tokens"

    return {
        "success": True,
        "balance": recharge_balance if isinstance(recharge_balance, (int, float)) else "N/A",
        "currency": "CNY",
        "recharge_balance": recharge_balance if isinstance(recharge_balance, (int, float)) else 0,
        "month_cost": month_cost if isinstance(month_cost, (int, float)) else 0,
        "today_cost": today_cost,
        "today_requests": today_requests,
        "today_tokens": today_tokens,
        "daily_history": daily_history,
        "model_stats": model_stats,
        "details": details,
        "auth_type": "api_key",
        "raw": {"summary": data, "usage": usage_data},
    }


def query_kimi(api_key):
    url = "https://api.moonshot.cn/v1/users/me/balance"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200 and data.get("status") == "success":
        d = data.get("data", {})
        balance = d.get("available_balance", 0)
        voucher = d.get("voucher_balance", 0)
        cash = d.get("cash_balance", 0)
        return {
            "success": True,
            "balance": balance,
            "voucher_balance": voucher,
            "cash_balance": cash,
            "currency": "CNY",
            "details": {
                "可用余额": f"¥{balance}",
                "现金余额": f"¥{cash}",
                "代金券余额": f"¥{voucher}",
            },
            "raw": data
        }
    return {"success": False, "error": data.get("error", data.get("message", "查询失败")), "raw": data}


def query_glm(api_key):
    # Try balance endpoints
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
                "details": {
                    "余额": f"¥{balance}" if isinstance(balance, (int, float)) else str(balance),
                },
                "endpoint_used": url,
                "raw": data
            }
    # Fallback: check key validity
    user_url = "https://open.bigmodel.cn/api/paas/v4/user/info"
    data, code = http_get(user_url, {"Authorization": f"Bearer {api_key}"})
    if code == 200:
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "key_valid": True,
            "details": {
                "状态": "Key有效",
                "提示": "余额请查看控制台",
            },
            "note": "智谱AI无公开余额API，请查看控制台",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "智谱AI无公开余额查询API"),
        "note": "余额请登录 https://bigmodel.cn/finance/overview",
        "raw": data
    }


def query_mimo(api_key):
    url = "https://api.xiaomimimo.com/v1/models"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200:
        models = [m.get("id", "") for m in data.get("data", [])]
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "key_valid": True,
            "details": {
                "状态": "Key有效",
                "可用模型": ", ".join(models[:5]) + ("..." if len(models) > 5 else ""),
                "模型数量": str(len(models)),
                "提示": "余额请查看控制台",
            },
            "note": "小米MiMo无余额查询API",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "Key无效或查询失败"),
        "key_valid": False,
        "raw": data
    }


def query_mimo_token_plan(api_key):
    """MiMo Token Plan - 查询用量信息"""
    url = "https://platform.xiaomimimo.com/api/v1/tokenPlan/usage"
    data, code = http_get(url, {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    })
    if code == 200 and not data.get("error"):
        # Parse token plan usage response
        total = data.get("total_tokens", data.get("total", 0))
        used = data.get("used_tokens", data.get("used", 0))
        remaining = data.get("remaining_tokens", data.get("remaining", 0))
        plan = data.get("plan_name", data.get("plan", ""))
        expire = data.get("expire_time", data.get("expires_at", ""))

        # Try nested response format
        if not total and "data" in data:
            d = data["data"]
            total = d.get("total_tokens", d.get("total", 0))
            used = d.get("used_tokens", d.get("used", 0))
            remaining = d.get("remaining_tokens", d.get("remaining", 0))
            plan = d.get("plan_name", d.get("plan", plan))
            expire = d.get("expire_time", d.get("expires_at", expire))

        usage_pct = round(used / total * 100, 1) if total else 0

        details = {
            "套餐": str(plan) if plan else "N/A",
            "总Token": f"{total:,}" if total else "N/A",
            "已使用": f"{used:,}" if used else "N/A",
            "剩余": f"{remaining:,}" if remaining else "N/A",
            "使用率": f"{usage_pct}%",
        }
        if expire:
            details["到期时间"] = str(expire)

        # Per-model breakdown if available
        models_usage = data.get("models_usage", data.get("model_usage", []))
        if not models_usage and "data" in data:
            models_usage = data["data"].get("models_usage", data["data"].get("model_usage", []))
        if models_usage:
            for mu in models_usage[:3]:
                model_name = mu.get("model", mu.get("model_name", ""))
                model_used = mu.get("used_tokens", mu.get("used", 0))
                if model_name:
                    details[f"模型 {model_name}"] = f"{model_used:,} tokens"

        return {
            "success": True,
            "balance": remaining if remaining else "N/A",
            "currency": "Tokens",
            "key_valid": True,
            "usage_total": total,
            "usage_used": used,
            "usage_remaining": remaining,
            "usage_percent": usage_pct,
            "plan_name": plan,
            "expire_time": expire,
            "details": details,
            "raw": data
        }

    # Fallback: try models endpoint to verify key
    fallback_url = "https://token-plan-cn.xiaomimimo.com/v1/models"
    data2, code2 = http_get(fallback_url, {"Authorization": f"Bearer {api_key}"})
    if code2 == 200:
        return {
            "success": True,
            "balance": "N/A",
            "currency": "Tokens",
            "key_valid": True,
            "details": {
                "状态": "Key有效",
                "提示": "用量接口暂不可用，请查看控制台",
            },
            "note": "Token Plan用量API暂不可用",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "Key无效或查询失败"),
        "key_valid": False,
        "raw": data
    }


def query_minimax(api_key):
    url = "https://api.minimax.chat/v1/models"
    data, code = http_get(url, {"Authorization": f"Bearer {api_key}"})
    if code == 200 and "models" in data:
        models = [m.get("model_name", m.get("id", "")) for m in data.get("models", [])]
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "key_valid": True,
            "details": {
                "状态": "Key有效",
                "可用模型": ", ".join(models[:5]) + ("..." if len(models) > 5 else ""),
                "模型数量": str(len(models)),
                "提示": "余额请查看控制台",
            },
            "note": "MiniMax无余额查询API",
            "raw": data
        }
    return {
        "success": False,
        "error": data.get("error", "Key无效或查询失败"),
        "key_valid": False,
        "raw": data
    }


# ============================================================
# Cookie 认证查询函数
# ============================================================

def _extract_glm_jwt(cookie_value):
    """从GLM Cookie中提取 bigmodel_token_production JWT"""
    match = re.search(r"bigmodel_token_production=([^;\s]+)", cookie_value)
    return match.group(1) if match else None


def query_glm_cookie(cookie_value):
    """GLM (智谱AI) - 通过浏览器Cookie+JWT查询用量报表
    
    GLM控制台API需要同时提供：
    1. Cookie头（完整cookie字符串）
    2. Authorization: Bearer <JWT>（从cookie中bigmodel_token_production字段提取）
    """
    # 从cookie中提取JWT
    jwt_token = _extract_glm_jwt(cookie_value)
    if not jwt_token:
        return {
            "success": False,
            "error": "Cookie中未找到bigmodel_token_production，请确认Cookie完整且有效",
            "auth_type": "cookie",
            "raw": {"cookie_keys": [k.split("=")[0] for k in cookie_value.split(";") if k.strip()]}
        }

    # 1. 查询账户报表（含余额、用量等完整信息）
    url = "https://bigmodel.cn/api/biz/account/query-customer-account-report"
    headers = {
        "Cookie": cookie_value,
        "Authorization": f"Bearer {jwt_token}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://bigmodel.cn/finance/overview",
        "Accept": "application/json, text/plain, */*",
    }
    data, code = http_get(url, headers, timeout=30)

    if code == 200 and not data.get("error") and data.get("success", True) is not False:
        # 智谱返回格式: { success: true, data: { balance, rechargeAmount, giveAmount, ... } }
        resp_data = data.get("data", data)
        if not isinstance(resp_data, dict):
            resp_data = data

        # 解析GLM特有的字段名
        balance = resp_data.get("balance", 0)
        available = resp_data.get("availableBalance", balance)
        recharge = resp_data.get("rechargeAmount", 0)
        give = resp_data.get("giveAmount", 0)
        total_spend = resp_data.get("totalSpendAmount", 0)
        today_spend = resp_data.get("todaySpendAmount", 0)
        frozen = resp_data.get("frozenBalance", 0)
        credit = resp_data.get("creditBalance")
        credit_status = resp_data.get("creditStatus", "")

        details = {
            "可用余额": f"¥{available}" if isinstance(available, (int, float)) else str(available),
            "充值金额": f"¥{recharge}" if isinstance(recharge, (int, float)) else str(recharge),
            "赠送金额": f"¥{give}" if isinstance(give, (int, float)) else str(give),
            "总消费": f"¥{total_spend}" if isinstance(total_spend, (int, float)) else str(total_spend),
            "认证方式": "Cookie",
        }
        if today_spend is not None:
            details["今日消费"] = f"¥{today_spend}" if isinstance(today_spend, (int, float)) else str(today_spend)
        if frozen and isinstance(frozen, (int, float)) and frozen > 0:
            details["冻结金额"] = f"¥{frozen}"
        if credit is not None:
            details["信用额度"] = f"¥{credit}" if isinstance(credit, (int, float)) else str(credit)
        if credit_status and credit_status != "NOT_OPEN":
            details["信用状态"] = str(credit_status)

        # 模型消费明细
        model_list = resp_data.get("modelSpendAmountList")
        if model_list and isinstance(model_list, list):
            for item in model_list[:5]:
                model_name = item.get("modelName", item.get("model", ""))
                model_spend = item.get("spendAmount", item.get("amount", 0))
                if model_name:
                    details[f"模型 {model_name}"] = f"¥{model_spend}"

        return {
            "success": True,
            "balance": available if isinstance(available, (int, float)) else (balance if isinstance(balance, (int, float)) else "N/A"),
            "currency": "CNY",
            "details": details,
            "auth_type": "cookie",
            "raw": data
        }

    # 如果报表接口失败，尝试余额充足性检查接口
    url2 = "https://bigmodel.cn/api/biz/account/getAccountBalanceEnough"
    data2, code2 = http_get(url2, headers, timeout=15)
    if code2 == 200 and not data2.get("error") and data2.get("success", True) is not False:
        resp_data2 = data2.get("data", data2)
        is_enough = resp_data2.get("isEnough", resp_data2.get("enough", None))
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "details": {
                "余额充足": "是" if is_enough else "否" if is_enough is not None else "未知",
                "认证方式": "Cookie",
                "提示": "详细余额请查看控制台",
            },
            "note": "余额充足性检查通过，详细数据需查看控制台",
            "auth_type": "cookie",
            "raw": data2
        }

    # Extract GLM-specific error message
    error_msg = data.get("msg", data.get("error", f"GLM Cookie已过期或无效 (HTTP {code})"))
    return {
        "success": False,
        "error": error_msg,
        "auth_type": "cookie",
        "raw": data
    }


def query_minimax_cookie(cookie_value):
    """MiniMax - 通过浏览器Cookie查询用量摘要"""
    headers = {
        "Cookie": cookie_value,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://platform.minimaxi.com/user-center/payment/balance",
        "Accept": "application/json, text/plain, */*",
    }

    # 1. 查询用量摘要
    url = "https://platform.minimaxi.com/backend/account/token_plan/usage_summary"
    data, code = http_get(url, headers, timeout=30)

    if code == 200 and not data.get("error"):
        resp_data = data.get("data", data)

        # 提取用量信息
        total = resp_data.get("total_tokens",
               resp_data.get("totalQuota",
               resp_data.get("total", 0)))
        used = resp_data.get("used_tokens",
              resp_data.get("usedQuota",
              resp_data.get("used", 0)))
        remaining = resp_data.get("remaining_tokens",
                   resp_data.get("remainingQuota",
                   resp_data.get("remaining",
                   resp_data.get("balance", 0))))

        # 尝试嵌套格式
        if not total and isinstance(resp_data, dict):
            for key in ["summary", "usage", "plan"]:
                if key in resp_data and isinstance(resp_data[key], dict):
                    d = resp_data[key]
                    total = d.get("total_tokens", d.get("total", total))
                    used = d.get("used_tokens", d.get("used", used))
                    remaining = d.get("remaining_tokens", d.get("remaining", remaining))

        usage_pct = round(used / total * 100, 1) if total else 0

        details = {
            "总配额": f"{total:,}" if total else "N/A",
            "已使用": f"{used:,}" if used else "N/A",
            "剩余": f"{remaining:,}" if remaining else "N/A",
            "使用率": f"{usage_pct}%",
            "认证方式": "Cookie",
        }

        # 提取更多字段
        for key in ["planName", "expireTime", "packageName", "resourceType"]:
            if key in resp_data and resp_data[key]:
                label = {
                    "planName": "套餐名称",
                    "expireTime": "到期时间",
                    "packageName": "资源包名称",
                    "resourceType": "资源类型",
                }.get(key, key)
                details[label] = str(resp_data[key])

        return {
            "success": True,
            "balance": remaining if remaining else "N/A",
            "currency": "Tokens",
            "usage_total": total,
            "usage_used": used,
            "usage_remaining": remaining,
            "usage_percent": usage_pct,
            "details": details,
            "auth_type": "cookie",
            "raw": data
        }

    # 2. 备选：查询Token Plan用量
    url2 = "https://platform.minimaxi.com/backend/account/token_plan/usage"
    data2, code2 = http_get(url2, headers, timeout=15)
    if code2 == 200 and not data2.get("error"):
        return {
            "success": True,
            "balance": "N/A",
            "currency": "Tokens",
            "details": {
                "状态": "Cookie有效",
                "认证方式": "Cookie",
                "提示": "详细用量请查看控制台",
            },
            "auth_type": "cookie",
            "raw": data2
        }

    # 3. 备选：Coding Plan 剩余量
    url3 = "https://platform.minimaxi.com/v1/api/openplatform/coding_plan/remains"
    data3, code3 = http_get(url3, headers, timeout=15)
    if code3 == 200 and not data3.get("error"):
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "details": {
                "状态": "Cookie有效",
                "认证方式": "Cookie",
                "Coding Plan": str(data3.get("data", data3)),
            },
            "auth_type": "cookie",
            "raw": data3
        }

    # Extract MiniMax-specific error message
    minimax_error = data.get("error",
                    data.get("msg",
                    data.get("message",
                    f"MiniMax Cookie已过期或无效 (HTTP {code})")))
    return {
        "success": False,
        "error": minimax_error,
        "auth_type": "cookie",
        "raw": data
    }


def query_deepseek_cookie(cookie_value):
    """DeepSeek - 通过浏览器Cookie查询完整用量信息
    
    DeepSeek控制台API:
    - /api/v0/users/get_user_summary → 充值余额, 月消费
    - /api/v0/usage/cost?month=X&year=Y → 每日消费明细 + 模型统计
    """
    headers = {
        "Cookie": cookie_value,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://platform.deepseek.com/",
        "Origin": "https://platform.deepseek.com",
        "Accept": "application/json, text/plain, */*",
    }

    now = datetime.now()
    current_month = now.month
    current_year = now.year
    today_str = now.strftime("%Y-%m-%d")

    # 1. 查询用户摘要（含充值余额、月消费）
    url = "https://platform.deepseek.com/api/v0/users/get_user_summary"
    data, code = http_get(url, headers, timeout=30)

    recharge_balance = 0
    month_cost = 0
    user_name = ""
    email = ""

    if code == 200 and data.get("code") == 0 and data.get("data"):
        resp_data = data["data"]

        # normal_wallets[0].balance → 充值余额
        normal_wallets = resp_data.get("normal_wallets", [])
        if normal_wallets and isinstance(normal_wallets, list):
            recharge_balance = normal_wallets[0].get("balance", 0)

        # monthly_costs[0].amount → 本月消费
        monthly_costs = resp_data.get("monthly_costs", [])
        if monthly_costs and isinstance(monthly_costs, list):
            month_cost = monthly_costs[0].get("amount", 0)

        user_name = resp_data.get("name", resp_data.get("username", ""))
        email = resp_data.get("email", "")

    # 2. 查询用量成本（每日消费 + 模型统计）
    usage_url = f"https://platform.deepseek.com/api/v0/usage/cost?month={current_month}&year={current_year}"
    usage_data, usage_code = http_get(usage_url, headers, timeout=30)

    today_cost = 0
    today_requests = 0
    today_tokens = 0
    daily_history = []
    model_stats = {}

    if usage_code == 200 and usage_data.get("code") == 0 and usage_data.get("data"):
        udata = usage_data["data"]

        # 解析每日消费数据
        daily_list = udata.get("daily_costs", udata.get("daily", udata.get("data", [])))
        if isinstance(daily_list, list):
            for day in daily_list:
                date_str = day.get("date", day.get("day", ""))
                cost = day.get("cost", day.get("amount", 0))
                requests = day.get("request_count", day.get("requests", day.get("count", 0)))
                tokens = day.get("token_count", day.get("tokens", day.get("total_tokens", 0)))

                entry = {
                    "date": date_str,
                    "cost": float(cost) if cost else 0,
                    "requests": int(requests) if requests else 0,
                    "tokens": int(tokens) if tokens else 0,
                }
                daily_history.append(entry)

                if date_str == today_str:
                    today_cost = entry["cost"]
                    today_requests = entry["requests"]
                    today_tokens = entry["tokens"]

        # 解析模型统计
        model_list = udata.get("model_costs", udata.get("models", udata.get("model_usage", [])))
        if isinstance(model_list, list):
            for m in model_list:
                model_name = m.get("model", m.get("name", ""))
                if model_name:
                    model_stats[model_name] = {
                        "requests": int(m.get("request_count", m.get("requests", 0))),
                        "tokens": int(m.get("token_count", m.get("tokens", 0))),
                        "cost": float(m.get("cost", m.get("amount", 0))),
                    }

    # 如果 get_user_summary 没返回充值余额，尝试从 usage/cost 中获取
    if not recharge_balance and usage_code == 200 and usage_data.get("data"):
        udata2 = usage_data["data"]
        wallets = udata2.get("wallets", udata2.get("normal_wallets", []))
        if wallets and isinstance(wallets, list):
            recharge_balance = wallets[0].get("balance", 0)

    details = {}
    if user_name:
        details["用户名"] = str(user_name)
    if email:
        details["邮箱"] = str(email)
    details["充值余额"] = f"¥{recharge_balance}" if isinstance(recharge_balance, (int, float)) else "N/A"
    details["本月消费"] = f"¥{month_cost}" if isinstance(month_cost, (int, float)) else "N/A"
    details["本日消费"] = f"¥{today_cost}" if today_cost else "¥0.00"
    details["本日请求"] = f"{today_requests:,}" if today_requests else "0"
    details["本日Token"] = f"{today_tokens:,}" if today_tokens else "0"
    details["认证方式"] = "Cookie"

    if model_stats:
        for model_name, ms in model_stats.items():
            details[f"模型 {model_name}"] = f"{ms['requests']}次 / {ms['tokens']:,} tokens"

    return {
        "success": True,
        "balance": recharge_balance if isinstance(recharge_balance, (int, float)) else "N/A",
        "currency": "CNY",
        "recharge_balance": recharge_balance if isinstance(recharge_balance, (int, float)) else 0,
        "month_cost": month_cost if isinstance(month_cost, (int, float)) else 0,
        "today_cost": today_cost,
        "today_requests": today_requests,
        "today_tokens": today_tokens,
        "daily_history": daily_history,
        "model_stats": model_stats,
        "details": details,
        "auth_type": "cookie",
        "raw": {"summary": data, "usage": usage_data},
    }


def query_kimi_cookie(cookie_value):
    """Kimi (Moonshot) - 通过浏览器Cookie查询用量摘要
    
    Moonshot控制台API使用 endpoint 参数格式
    """
    headers = {
        "Cookie": cookie_value,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://platform.moonshot.cn/console/account",
        "Origin": "https://platform.moonshot.cn",
        "Accept": "application/json, text/plain, */*",
    }

    # 1. 查询组织账户信息
    url = "https://platform.moonshot.cn/api?endpoint=organizationAccountInfo"
    data, code = http_get(url, headers, timeout=30)

    if code == 200 and data.get("code") == 0:
        resp_data = data.get("data", data)
        if isinstance(resp_data, dict):
            # 解析Kimi特有的字段
            balance = resp_data.get("balance", resp_data.get("available_balance", 0))
            total_used = resp_data.get("total_used", resp_data.get("consumed", 0))
            org_name = resp_data.get("name", resp_data.get("organization_name", ""))
            org_id = resp_data.get("oid", resp_data.get("organization_id", ""))

            details = {
                "可用余额": f"¥{balance}" if isinstance(balance, (int, float)) else str(balance),
                "认证方式": "Cookie",
            }
            if total_used:
                details["已消费"] = f"¥{total_used}" if isinstance(total_used, (int, float)) else str(total_used)
            if org_name:
                details["组织名称"] = str(org_name)
            if org_id:
                details["组织ID"] = str(org_id)

            return {
                "success": True,
                "balance": balance if isinstance(balance, (int, float)) else "N/A",
                "currency": "CNY",
                "details": details,
                "auth_type": "cookie",
                "raw": data,
            }

    # 2. 备选：查询Context Caching节省金额
    url2 = "https://platform.moonshot.cn/api?endpoint=contextCachingSavedAmount"
    data2, code2 = http_get(url2, headers, timeout=15)
    if code2 == 200 and data2.get("code") == 0:
        resp_data2 = data2.get("data", {})
        saved = resp_data2.get("saved_amount", resp_data2.get("amount", 0)) if isinstance(resp_data2, dict) else 0
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "details": {
                "Context Cache节省": f"¥{saved}" if isinstance(saved, (int, float)) else str(saved),
                "状态": "Cookie有效",
                "认证方式": "Cookie",
            },
            "auth_type": "cookie",
            "raw": data2,
        }

    # 3. 备选：查询发票金额
    url3 = "https://platform.moonshot.cn/api?endpoint=invoiceAmount"
    data3, code3 = http_get(url3, headers, timeout=15)
    if code3 == 200 and data3.get("code") == 0:
        return {
            "success": True,
            "balance": "N/A",
            "currency": "CNY",
            "details": {
                "状态": "Cookie有效",
                "认证方式": "Cookie",
                "提示": "详细余额请查看控制台",
            },
            "auth_type": "cookie",
            "raw": data3,
        }

    # Extract error message
    error_msg = data.get("message", data.get("error", f"Kimi Cookie已过期或无效 (HTTP {code})"))
    if data.get("code") == 401:
        error_msg = "Cookie已过期或无效，请重新登录获取"
    return {
        "success": False,
        "error": error_msg,
        "auth_type": "cookie",
        "raw": data,
    }


def query_mimo_cookie(cookie_value):
    """MiMo (小米) - 通过浏览器Cookie查询Token Plan用量 + 套餐详情

    MiMo Token Plan API: /api/v1/tokenPlan/usage
    响应格式:
    {
        "code": 0,
        "data": {
            "monthUsage": { "percent": 0.5, "items": [{ "name": "month_total_token", "used": N, "limit": N }] },
            "usage": { "percent": 0.5, "items": [{ "name": "plan_total_token", "used": N, "limit": N }, ...] }
        }
    }
    """
    headers = {
        "Cookie": cookie_value,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://platform.xiaomimimo.com/",
        "Origin": "https://platform.xiaomimimo.com",
        "Accept": "application/json, text/plain, */*",
    }

    def _find_item(items, name):
        """在 items 列表中按 name 查找条目"""
        for it in items:
            if it.get("name") == name:
                return it
        return {}

    url = "https://platform.xiaomimimo.com/api/v1/tokenPlan/usage"
    detail_url = "https://platform.xiaomimimo.com/api/v1/tokenPlan/detail"
    data, code = http_get(url, headers, timeout=30)
    detail_data, detail_code = http_get(detail_url, headers, timeout=30)

    if code == 200 and data.get("code") == 0:
        resp_data = data.get("data", data)
        month_data = resp_data.get("monthUsage", {})
        plan_data = resp_data.get("usage", {})

        # --- 月度用量 (monthUsage) ---
        month_pct = month_data.get("percent", 0)
        month_items = month_data.get("items", [])
        month_item = _find_item(month_items, "month_total_token")
        month_used = month_item.get("used", 0)
        month_limit = month_item.get("limit", 0)

        # --- 套餐总用量 (usage) ---
        plan_pct = plan_data.get("percent", 0)
        plan_items = plan_data.get("items", [])
        plan_item = _find_item(plan_items, "plan_total_token")
        plan_used = plan_item.get("used", 0)
        plan_limit = plan_item.get("limit", 0)
        plan_remaining = plan_limit - plan_used if plan_limit else 0

        # 补偿 token（如有）
        comp_item = _find_item(plan_items, "compensation_total_token")
        comp_used = comp_item.get("used", 0)
        comp_limit = comp_item.get("limit", 0)

        usage_pct = round(plan_pct * 100, 1) if plan_pct else (
            round(plan_used / plan_limit * 100, 1) if plan_limit else 0
        )
        month_pct_display = round(month_pct * 100, 1) if month_pct else (
            round(month_used / month_limit * 100, 1) if month_limit else 0
        )

        details = {
            "套餐总Token": f"{plan_limit:,}" if plan_limit else "N/A",
            "套餐已使用": f"{plan_used:,}" if plan_used else "N/A",
            "套餐剩余": f"{plan_remaining:,}" if plan_limit else "N/A",
            "套餐使用率": f"{usage_pct}%",
            "本月Token": f"{month_limit:,}" if month_limit else "N/A",
            "本月已使用": f"{month_used:,}" if month_used else "N/A",
            "本月使用率": f"{month_pct_display}%",
            "认证方式": "Cookie (小米SSO)",
        }
        if comp_limit > 0:
            details["补偿Token总额"] = f"{comp_limit:,}"
            details["补偿已使用"] = f"{comp_used:,}"

        # --- 套餐详情 (tokenPlan/detail) ---
        plan_detail = {}
        if detail_code == 200 and detail_data.get("code") == 0:
            plan_detail = detail_data.get("data", {})

        plan_name = plan_detail.get("planName", "")
        plan_code = plan_detail.get("planCode", "")
        plan_expiry = plan_detail.get("currentPeriodEnd", "")
        plan_expired = plan_detail.get("expired", False)
        auto_renew = plan_detail.get("enableAutoRenew", False)
        has_subscribed = plan_detail.get("hasAutoRenewSubscribed", False)

        if plan_name:
            details["套餐类型"] = plan_name
        if plan_expiry:
            details["有效期至"] = plan_expiry
        if plan_expired:
            details["状态"] = "已过期"
        elif plan_expiry:
            details["状态"] = "生效中"
        if auto_renew:
            details["自动续费"] = "已开启" if has_subscribed else "已启用(未确认)"
        else:
            details["自动续费"] = "未开启"

        return {
            "success": True,
            "balance": plan_remaining,
            "currency": "Tokens",
            "usage_total": plan_limit,
            "usage_used": plan_used,
            "usage_remaining": plan_remaining,
            "usage_percent": usage_pct,
            "month_used": month_used,
            "month_limit": month_limit,
            "month_percent": month_pct_display,
            "plan_name": plan_name,
            "plan_code": plan_code,
            "plan_expiry": plan_expiry,
            "plan_expired": plan_expired,
            "auto_renew": auto_renew,
            "details": details,
            "auth_type": "cookie",
            "raw": data,
        }

    # --- 错误处理 ---
    error_msg = data.get("message", f"MiMo Cookie已过期或无效 (HTTP {code})")
    if data.get("code") == 401:
        error_msg = "Cookie已过期或无效，需通过小米账号SSO登录重新获取"
    return {
        "success": False,
        "error": error_msg,
        "auth_type": "cookie",
        "raw": data,
    }


def query_mimo_non_token_cookie(cookie_value):
    """MiMo 按量付费 (Non-Token Plan) - 通过浏览器Cookie查询CNY余额和用量

    Non-Token Plan APIs:
    - /api/v1/balance → CNY 余额信息
    - /api/v1/usage → token用量 + 费用 + 速率限制
    """
    headers = {
        "Cookie": cookie_value,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://platform.xiaomimimo.com/",
        "Origin": "https://platform.xiaomimimo.com",
        "Accept": "application/json, text/plain, */*",
    }

    balance_url = "https://platform.xiaomimimo.com/api/v1/balance"
    usage_url = "https://platform.xiaomimimo.com/api/v1/usage"
    balance_data, balance_code = http_get(balance_url, headers, timeout=30)
    usage_data, usage_code = http_get(usage_url, headers, timeout=30)

    if balance_code == 200 and balance_data.get("code") == 0:
        b = balance_data.get("data", {})
        u = usage_data.get("data", {}) if usage_code == 200 and usage_data.get("code") == 0 else {}

        total_balance = float(b.get("balance", 0))
        gift_balance = float(b.get("giftBalance", 0))
        cash_balance = float(b.get("cashBalance", 0))
        frozen_balance = float(b.get("frozenBalance", 0))
        overdraft = float(b.get("overdraftLimit", 0))
        currency = b.get("currency", "CNY")

        token_usage = u.get("tokenUsage", {})
        cost_usage = u.get("costUsage", {})
        rate_limit = u.get("accountRateLimit", {})
        plugin_usage = u.get("pluginUsage", {})

        input_tokens = token_usage.get("inputToken", 0)
        output_tokens = token_usage.get("outputToken", 0)
        cache_tokens = token_usage.get("cacheToken", 0)
        total_cost = cost_usage.get("totalCost", "0.00")
        month_cost = cost_usage.get("currentMonthCost", "0.00")
        tpm = rate_limit.get("tpm", 0)
        rpm = rate_limit.get("rpm", 0)
        concurrency = rate_limit.get("concurrency", 0)
        total_requests = plugin_usage.get("totalRequestCount", "0")
        web_search = plugin_usage.get("webSearchRequestCount", "0")

        details = {
            "总余额": f"¥{total_balance:.2f}",
            "赠送余额": f"¥{gift_balance:.2f}",
            "现金余额": f"¥{cash_balance:.2f}",
        }
        if frozen_balance > 0:
            details["冻结金额"] = f"¥{frozen_balance:.2f}"
        if overdraft > 0:
            details["透支额度"] = f"¥{overdraft:.2f}"
        details["货币"] = currency
        details["输入Token"] = f"{input_tokens:,}"
        details["输出Token"] = f"{output_tokens:,}"
        details["缓存Token"] = f"{cache_tokens:,}"
        details["总费用"] = f"¥{total_cost}"
        details["本月费用"] = f"¥{month_cost}"
        if tpm:
            details["TPM限制"] = f"{tpm:,}"
        if rpm:
            details["RPM限制"] = f"{rpm:,}"
        if concurrency:
            details["并发数"] = f"{concurrency}"
        if int(total_requests) > 0:
            details["总请求数"] = total_requests
        if int(web_search) > 0:
            details["搜索请求"] = web_search
        details["认证方式"] = "Cookie (小米SSO)"

        return {
            "success": True,
            "balance": total_balance,
            "currency": currency,
            "gift_balance": gift_balance,
            "cash_balance": cash_balance,
            "frozen_balance": frozen_balance,
            "total_cost": total_cost,
            "month_cost": month_cost,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cache_tokens": cache_tokens,
            "tpm": tpm,
            "rpm": rpm,
            "concurrency": concurrency,
            "total_requests": total_requests,
            "web_search": web_search,
            "details": details,
            "auth_type": "cookie",
            "raw": {"balance": balance_data, "usage": usage_data},
        }

    error_msg = balance_data.get("message", f"MiMo Cookie已过期或无效 (HTTP {balance_code})")
    if balance_data.get("code") == 401:
        error_msg = "Cookie已过期或无效，需通过小米账号SSO登录重新获取"
    return {
        "success": False,
        "error": error_msg,
        "auth_type": "cookie",
        "raw": {"balance": balance_data, "usage": usage_data},
    }


def test_cookie(platform_type, cookie_value):
    """测试Cookie是否有效"""
    cookie_fn_map = {
        "glm": query_glm_cookie,
        "minimax": query_minimax_cookie,
        "deepseek": query_deepseek_cookie,
        "kimi": query_kimi_cookie,
        "mimo": query_mimo_non_token_cookie,
        "mimo_token_plan": query_mimo_cookie,
    }
    fn = cookie_fn_map.get(platform_type)
    if fn:
        return fn(cookie_value)
    return {"success": False, "error": f"不支持Cookie认证的平台: {platform_type}"}


QUERY_MAP = {
    "deepseek": query_deepseek,
    "deepseek_cookie": query_deepseek_cookie,
    "kimi": query_kimi,
    "kimi_cookie": query_kimi_cookie,
    "glm": query_glm,
    "glm_cookie": query_glm_cookie,
    "mimo": query_mimo,
    "mimo_cookie": query_mimo_non_token_cookie,
    "mimo_token_plan": query_mimo_token_plan,
    "mimo_token_plan_cookie": query_mimo_cookie,
    "minimax": query_minimax,
    "minimax_cookie": query_minimax_cookie,
}

COOKIE_SUPPORTED = {"glm", "minimax", "kimi", "mimo", "mimo_token_plan"}

# ============================================================
# 预设平台配置
# ============================================================

PRESET_PLATFORMS = {
    "deepseek": {
        "name": "DeepSeek",
        "type": "deepseek",
        "color": "#4D6BFE",
        "console_url": "https://platform.deepseek.com/account_detail",
        "docs_url": "https://platform.deepseek.com/api-docs",
        "balance_api": "https://api.deepseek.com/user/balance",
        "description": "深度求索 - AI大模型",
    },
    "kimi": {
        "name": "Kimi (Moonshot)",
        "type": "kimi",
        "color": "#6366f1",
        "console_url": "https://platform.moonshot.cn/account",
        "docs_url": "https://platform.moonshot.cn/docs",
        "balance_api": "https://api.moonshot.cn/v1/users/me/balance",
        "description": "月之暗面 - Kimi AI助手",
    },
    "glm": {
        "name": "GLM (智谱AI)",
        "type": "glm",
        "color": "#2B5DE9",
        "console_url": "https://bigmodel.cn/finance/overview",
        "docs_url": "https://bigmodel.cn/dev/howuse/introduction",
        "description": "智谱AI - GLM系列模型",
    },
    "mimo": {
        "name": "Xiaomi MiMo",
        "type": "mimo",
        "color": "#FF6900",
        "console_url": "https://platform.xiaomimimo.com/#/console/balance",
        "docs_url": "https://platform.xiaomimimo.com",
        "description": "小米MiMo - 按量付费",
    },
    "mimo_token_plan": {
        "name": "MiMo Token Plan",
        "type": "mimo_token_plan",
        "color": "#E65100",
        "console_url": "https://platform.xiaomimimo.com/#/console/balance",
        "docs_url": "https://platform.xiaomimimo.com",
        "usage_api": "https://platform.xiaomimimo.com/api/v1/tokenPlan/usage",
        "description": "小米MiMo - Token套餐计划",
    },
    "minimax": {
        "name": "MiniMax",
        "type": "minimax",
        "color": "#3B82F6",
        "console_url": "https://platform.minimaxi.com/user-center/payment/balance",
        "docs_url": "https://platform.minimaxi.com/docs/api",
        "description": "MiniMax - AI大模型平台",
    },
}

# ============================================================
# HTTP Server
# ============================================================

class MonitorHandler(SimpleHTTPRequestHandler):

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            super().log_message(fmt, *args)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/" or path == "/index.html":
            self._serve_file("index.html", "text/html")
        elif path == "/style.css":
            self._serve_file("style.css", "text/css")
        elif path == "/app.js":
            self._serve_file("app.js", "application/javascript")
        elif path == "/api/config":
            self._json_response(load_config())
        elif path == "/api/presets":
            self._json_response(PRESET_PLATFORMS)
        elif path == "/api/check-all":
            self._handle_check_all()
        elif path.startswith("/api/usage"):
            self._handle_usage_get()
        elif path.startswith("/logos/"):
            self._serve_static(path)
        else:
            self.send_error(404)

    def do_POST(self):
        path = self.path.split("?")[0]
        if path == "/api/config":
            self._handle_save_config()
        elif path == "/api/config/platform":
            self._handle_save_platform()
        elif path == "/api/config/platform/delete":
            self._handle_delete_platform()
        elif path == "/api/balance/check":
            self._handle_check_platform()
        elif path == "/api/cookie/test":
            self._handle_cookie_test()
        elif path == "/api/usage/log":
            self._handle_usage_log()
        elif path == "/api/usage/clear":
            self._handle_usage_clear()
        elif path == "/api/usage/export":
            self._handle_usage_export()
        else:
            self.send_error(404)

    def _serve_static(self, path):
        filepath = os.path.join(BASE_DIR, path.lstrip("/"))
        if os.path.exists(filepath) and os.path.isfile(filepath):
            ext = filepath.split(".")[-1].lower()
            ct = {"ico": "image/x-icon", "png": "image/png", "svg": "image/svg+xml",
                  "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, "application/octet-stream")
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(content)
        else:
            self.send_error(404)

    def _serve_file(self, filename, content_type):
        filepath = os.path.join(BASE_DIR, filename)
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
            cfg["platforms"][pid] = {
                "name": body.get("name", pid),
                "enabled": True,
                "api_key": body.get("api_key", ""),
                "base_url": body.get("base_url", ""),
                "color": body.get("color", "#888"),
                "console_url": body.get("console_url", ""),
                "docs_url": body.get("docs_url", ""),
                "description": body.get("description", ""),
                "auth_type": body.get("auth_type", "api_key"),
                "cookie": body.get("cookie", ""),
            }
        else:
            for key in ["name", "enabled", "api_key", "base_url", "color",
                         "console_url", "docs_url", "description",
                         "auth_type", "cookie"]:
                if key in body:
                    cfg["platforms"][pid][key] = body[key]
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

        auth_type = platform.get("auth_type", "api_key")
        api_key = platform.get("api_key", "")
        cookie = platform.get("cookie", "")

        # 决定查询函数
        if auth_type == "cookie" and cookie:
            query_key = f"{pid}_cookie"
            query_fn = QUERY_MAP.get(query_key)
            if query_fn:
                result = query_fn(cookie)
            elif pid in COOKIE_SUPPORTED:
                # 回退到通用cookie查询
                result = test_cookie(pid, cookie)
            else:
                self._json_response({"success": False, "error": f"平台 {pid} 不支持Cookie认证"})
                return
        else:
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
        result["auth_type"] = auth_type
        # Log usage record
        if result.get("success"):
            add_usage_record({
                "platform": pid,
                "model": "balance_check",
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0,
                "status": "success",
                "note": f"余额查询 ({auth_type}): {result.get('balance', 'N/A')}",
            })
        self._json_response(result)

    def _handle_check_all(self):
        cfg = load_config()
        results = []
        for pid, platform in cfg["platforms"].items():
            if not platform.get("enabled", False):
                continue

            auth_type = platform.get("auth_type", "api_key")
            api_key = platform.get("api_key", "")
            cookie = platform.get("cookie", "")

            # 决定查询函数
            if auth_type == "cookie" and cookie:
                query_key = f"{pid}_cookie"
                query_fn = QUERY_MAP.get(query_key)
                if query_fn:
                    result = query_fn(cookie)
                elif pid in COOKIE_SUPPORTED:
                    result = test_cookie(pid, cookie)
                else:
                    results.append({
                        "platform_id": pid,
                        "platform_name": platform.get("name", pid),
                        "success": False,
                        "error": f"平台 {pid} 不支持Cookie认证",
                    })
                    continue
            else:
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
            result["auth_type"] = auth_type
            results.append(result)
        self._json_response({"results": results, "timestamp": datetime.now().isoformat()})

    def _handle_cookie_test(self):
        body = self._read_body()
        platform_type = body.get("platform_type", "")
        cookie_value = body.get("cookie", "")
        if not platform_type or not cookie_value:
            self._json_response({"success": False, "error": "缺少 platform_type 或 cookie"}, 400)
            return
        # 允许直接测试任意平台类型，即使不在 COOKIE_SUPPORTED 中
        result = test_cookie(platform_type, cookie_value)
        result["platform_type"] = platform_type
        self._json_response(result)

    def _handle_usage_get(self):
        from urllib.parse import urlparse, parse_qs
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        days = int(params.get("days", ["7"])[0])
        days = min(days, 30)
        summary = get_usage_summary(days)
        self._json_response(summary)

    def _handle_usage_log(self):
        body = self._read_body()
        if not body.get("platform"):
            self._json_response({"success": False, "error": "缺少 platform 字段"}, 400)
            return
        record = add_usage_record({
            "platform": body["platform"],
            "model": body.get("model", "unknown"),
            "input_tokens": body.get("input_tokens", 0),
            "output_tokens": body.get("output_tokens", 0),
            "cost": body.get("cost", 0),
            "latency_ms": body.get("latency_ms", 0),
            "status": body.get("status", "success"),
            "note": body.get("note", ""),
        })
        self._json_response({"success": True, "record": record})

    def _handle_usage_clear(self):
        save_usage_log({"records": [], "daily_stats": {}, "platform_stats": {}})
        self._json_response({"success": True, "message": "用量数据已清空"})

    def _handle_usage_export(self):
        body = self._read_body()
        days = body.get("days", 30)
        log = load_usage_log()
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        records = [r for r in log["records"] if r.get("date", "") >= cutoff]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "timestamp", "date", "platform", "model", "input_tokens",
            "output_tokens", "cost", "latency_ms", "status", "note"
        ])
        writer.writeheader()
        for r in records:
            writer.writerow({k: r.get(k, "") for k in writer.fieldnames})
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="usage_{datetime.now().strftime("%Y%m%d")}.csv"')
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(output.getvalue().encode("utf-8-sig"))


class ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True
    allow_reuse_port = True

def main():
    port = int(os.environ.get("PORT", 9120))
    server = ReusableHTTPServer(("0.0.0.0", port), MonitorHandler)
    print(f"AI Model Monitor Server running on http://0.0.0.0:{port}")
    print(f"Dashboard: http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
        server.server_close()

if __name__ == "__main__":
    main()
