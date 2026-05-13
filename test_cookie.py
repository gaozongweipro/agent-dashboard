#!/usr/bin/env python3
"""Quick test for AI Model Monitor server"""
import urllib.request
import json

def test_endpoint(path, method="GET", data=None):
    url = f"http://localhost:9120{path}"
    headers = {"Content-Type": "application/json"}
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        result = json.loads(resp.read().decode())
        print(f"[OK] {path}")
        return result
    except Exception as e:
        print(f"[FAIL] {path}: {e}")
        return None

# Test 1: Config endpoint
print("=== Test 1: Config ===")
config = test_endpoint("/api/config")
if config:
    platforms = config.get("platforms", {})
    print(f"  Platforms: {list(platforms.keys())}")
    for pid, p in platforms.items():
        print(f"  - {pid}: auth_type={p.get('auth_type')}, cookie={'yes' if p.get('cookie') else 'no'}")

# Test 2: Check all
print("\n=== Test 2: Check All ===")
results = test_endpoint("/api/check-all")
if results:
    for r in results.get("results", []):
        status = "✓" if r.get("success") else "✗"
        print(f"  {status} {r.get('platform_name')}: balance={r.get('balance')}, auth={r.get('auth_type')}")
        if r.get("details"):
            for k, v in list(r["details"].items())[:6]:
                print(f"    {k}: {v}")

# Test 3: Cookie test for GLM (from config)
print("\n=== Test 3: GLM Cookie Test ===")
if config and "glm" in config.get("platforms", {}):
    glm_cookie = config["platforms"]["glm"].get("cookie", "")
    if glm_cookie:
        result = test_endpoint("/api/cookie/test", "POST", {
            "platform_type": "glm",
            "cookie": glm_cookie
        })
        if result:
            print(f"  Success: {result.get('success')}")
            if result.get("details"):
                for k, v in list(result["details"].items())[:6]:
                    print(f"    {k}: {v}")
    else:
        print("  No cookie configured")

print("\nDone!")
