import json
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8765"


def call(path, method="GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read())


with urlopen(BASE + "/", timeout=10) as response:
    page = response.read().decode()
    assert response.status == 200 and "Field Notes" in page

created = call(
    "/api/notes",
    "POST",
    {"title": "Emulator probe", "body": "Python backend online"},
)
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
print("PASS: Android embedded Python HTTP + SQLite CRUD + bundled web frontend")
