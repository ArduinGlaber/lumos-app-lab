"""Authenticated emulator probe for the Android loopback API."""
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
    raise AssertionError("Debug API token was not available to the emulator test harness")


def call(path, method="GET", payload=None, token=TOKEN):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    request = Request(BASE + path, data=data, method=method, headers=headers)
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read())


def expect_unauthorized(path, method="GET", payload=None, token=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    request = Request(BASE + path, data=data, method=method, headers=headers)
    try:
        urlopen(request, timeout=10)
    except HTTPError as error:
        assert error.code == 401, f"{method} {path}: expected 401, got {error.code}"
        return
    raise AssertionError(f"{method} {path}: unauthenticated request was accepted")


with urlopen(BASE + "/", timeout=10) as response:
    page = response.read().decode("utf-8")
    assert response.status == 200 and "Field Notes" in page

expect_unauthorized("/api/notes")
expect_unauthorized("/api/notes", "POST", {"title": "unauthorized"})
expect_unauthorized("/api/notes/1", "PUT", {"title": "unauthorized"})
expect_unauthorized("/api/notes/1", "DELETE")
expect_unauthorized("/api/notes", token="invalid-token")

created = call("/api/notes", "POST", {"title": "Emulator probe", "body": "Python backend online"})
note_id = created["id"]
assert call("/api/notes?q=online")[0]["id"] == note_id

updated = call(
    "/api/notes/" + str(note_id),
    "PUT",
    {"title": "Updated probe", "body": "CRUD passed"},
)
assert updated["title"] == "Updated probe"

call("/api/notes/" + str(note_id), "DELETE")
assert call("/api/notes") == []
print("PASS: Android authenticated API + HTTP 401 rejection + SQLite CRUD/search + bundled frontend")
