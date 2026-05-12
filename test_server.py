#!/usr/bin/env python3
import urllib.request, json

try:
    resp = urllib.request.urlopen('http://localhost:9120/api/config', timeout=5)
    data = json.loads(resp.read())
    print('Server OK! Platforms:', list(data.get('platforms', {}).keys()))
    print('Settings:', data.get('settings', {}))
except Exception as e:
    print(f'Server error: {e}')
