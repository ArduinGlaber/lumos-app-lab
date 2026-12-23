"""Emulator HTTP probe for the domain-neutral Hello Lumos sample."""
import json
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8765"
TOKEN = subprocess.check_output(
    ["adb", "shell", "run-as", "org.lumos.generated", "cat", "files/lumos-debug-token"],
    text=True,
).strip()
if len(TOKEN) != 64:
    raise AssertionError("Debug API token is unavailable")


def request(path, method="GET", payload=None, token=TOKEN):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
        headers["Content-Type"] = "application/json"
    req = Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urlopen(req, timeout=10) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, error.read()


status, page = request("/")
assert status == 200 and b"Hello, Lumos." in page
status, _ = request("/api/health", token=None)
assert status == 401
status, body = request("/api/health")
assert status == 200
health = json.loads(body)
assert health["ok"] is True and health["app"] == "hello-lumos"
status, body = request("/api/echo", "POST", {"origin": "android-emulator", "value": 42})
assert status == 201
assert json.loads(body)["received"] == {"origin": "android-emulator", "value": 42}
print("PASS: independent Hello Lumos Android WebView + authenticated generic API")
