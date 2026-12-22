"""Unauthenticated emulator probe: UI is served, private API is denied."""
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8765"

with urlopen(BASE + "/", timeout=10) as response:
    page = response.read().decode("utf-8")
    assert response.status == 200 and "Field Notes" in page


def expect_unauthorized(path, method="GET", payload=None):
    data = payload.encode("utf-8") if payload is not None else None
    request = Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        urlopen(request, timeout=10)
    except HTTPError as error:
        assert error.code == 401, f"{method} {path}: expected 401, got {error.code}"
        assert error.headers.get("Cache-Control") == "no-store"
        return
    raise AssertionError(f"{method} {path}: unauthenticated request was accepted")


expect_unauthorized("/api/notes")
expect_unauthorized("/api/notes", "POST", '{"title":"unauthorized"}')
expect_unauthorized("/api/notes/1", "PUT", '{"title":"unauthorized"}')
expect_unauthorized("/api/notes/1", "DELETE")
print("PASS: Android WebView frontend served; unauthenticated API CRUD denied")
