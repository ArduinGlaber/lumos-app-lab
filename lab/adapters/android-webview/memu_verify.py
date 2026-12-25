#!/usr/bin/env python3
"""Install and verify the authenticated Lumos Android WebView app on MEmu via ADB."""
from __future__ import annotations
import argparse, json, re, subprocess, sys, time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_PACKAGE = "org.lumos.generated"
DEFAULT_COMPONENT = "org.lumos.generated/.MainActivity"
NOTE_TITLE = "Lumos MEmu security persistence probe"
NOTE_BODY = "Created through authenticated loopback API before force-stop."

def run(command, timeout=30, check=True):
    result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}\n{result.stdout}")
    return result.stdout.strip()

class MEmuVerifier:
    def __init__(self, args):
        self.serial, self.apk = args.serial, args.apk.resolve()
        self.package, self.component = args.package, args.component
        self.remote_port, self.forward_port = args.remote_port, args.forward_port
        self.base = f"http://127.0.0.1:{self.forward_port}"
        self.adb = ["adb", "-s", self.serial]
        self.forwarded, self.token, self.note_id = False, None, None

    def adb_run(self, *args, timeout=30, check=True):
        return run(self.adb + list(args), timeout=timeout, check=check)

    def get_token(self):
        token = self.adb_run("shell", "run-as", self.package, "cat", "files/lumos-debug-token").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", token):
            raise RuntimeError("Debug session token is absent or is not 256-bit lowercase hex.")
        return token

    def http(self, path, method="GET", payload=None, token=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {}
        if token is not None: headers["Authorization"] = "Bearer " + token
        if body is not None: headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=body, method=method, headers=headers)
        try:
            with urlopen(request, timeout=8) as response: return response.status, response.read()
        except HTTPError as error: return error.code, error.read()
        except URLError as error: raise RuntimeError(f"Forwarded API unreachable at {self.base}: {error}") from error

    def wait_for_app(self, old_token=None):
        deadline, last_error = time.monotonic() + 45, None
        while time.monotonic() < deadline:
            pid = self.adb_run("shell", "pidof", self.package, check=False)
            if pid:
                try:
                    token = self.get_token()
                    if old_token is None or token != old_token:
                        status, _ = self.http("/api/notes", token=token)
                        if status == 200: return pid, token
                except Exception as error: last_error = error
            time.sleep(1)
        raise RuntimeError(f"App/server not ready after 45 seconds. Last error: {last_error}")

    def verify_listener_loopback(self):
        table = self.adb_run("shell", "cat", "/proc/net/tcp")
        port = f"{self.remote_port:04X}"
        matches = []
        for line in table.splitlines()[1:]:
            fields = line.split()
            if len(fields) > 3 and fields[3] == "0A" and fields[1].upper().endswith(":" + port):
                matches.append(fields[1].upper())
        expected = f"0100007F:{port}"
        if matches != [expected]:
            raise RuntimeError(f"Expected only 127.0.0.1:{self.remote_port} LISTEN socket in /proc/net/tcp; observed {matches or 'no listener'}.")
        print(f"PASS: device listener is 127.0.0.1:{self.remote_port} (not 0.0.0.0)")

    def check_no_crash(self):
        logs = self.adb_run("logcat", "-d", "-v", "brief", timeout=30)
        java_crash = "FATAL EXCEPTION" in logs and f"Process: {self.package}" in logs
        native_crash = re.search(r"Fatal signal.*[(]" + re.escape(self.package) + r"[)]", logs, re.I)
        if java_crash or native_crash:
            marker = "FATAL EXCEPTION" if java_crash else native_crash.group(0)
            index = logs.find(marker)
            lines = logs.splitlines()
            line_index = logs[:index].count("\n")
            raise RuntimeError("App crash signature found in logcat:\n" + "\n".join(lines[max(0,line_index-8):line_index+18]))
        print("PASS: no app crash signature found in captured logcat")

    def run_all(self):
        if not self.apk.is_file(): raise FileNotFoundError(f"APK not found: {self.apk}")
        run(["adb", "version"])
        if self.adb_run("get-state") != "device": raise RuntimeError(f"ADB target {self.serial} is not ready.")
        print("Target:", self.serial)
        print("Android release:", self.adb_run("shell", "getprop", "ro.build.version.release"))
        self.adb_run("logcat", "-c")
        print("Installing debug APK...")
        self.adb_run("install", "-r", str(self.apk), timeout=180)
        self.adb_run("forward", f"tcp:{self.forward_port}", f"tcp:{self.remote_port}")
        self.forwarded = True
        print("Launching app and waiting for authenticated server...")
        self.adb_run("shell", "am", "start", "-n", self.component)
        pid1, token1 = self.wait_for_app()
        self.token = token1
        print(f"PASS: app process started (PID {pid1})")

        status, page = self.http("/")
        if status != 200 or b"Field Notes" not in page: raise RuntimeError(f"Bundled frontend failed: HTTP {status}")
        print("PASS: bundled WebView frontend responds HTTP 200")
        status, _ = self.http("/api/notes")
        if status != 401: raise RuntimeError(f"Missing token expected HTTP 401, got {status}")
        status, _ = self.http("/api/notes", token="0" * 64)
        if status != 401: raise RuntimeError(f"Invalid token expected HTTP 401, got {status}")
        print("PASS: missing and incorrect Bearer credentials both return HTTP 401")
        self.verify_listener_loopback()

        status, body = self.http("/api/notes", "POST", {"title": NOTE_TITLE, "body": NOTE_BODY}, token1)
        if status != 201: raise RuntimeError(f"Authenticated create expected HTTP 201, got {status}: {body!r}")
        self.note_id = json.loads(body)["id"]
        print(f"PASS: authenticated API created persistence fixture (id {self.note_id})")

        print("Force-stopping app without uninstalling or clearing data...")
        self.adb_run("shell", "am", "force-stop", self.package)
        time.sleep(2)
        remaining = self.adb_run("shell", "pidof", self.package, check=False)
        if re.search(r"\b[0-9]+\b", remaining): raise RuntimeError(f"Process still exists after force-stop: {remaining}")
        self.adb_run("shell", "am", "start", "-n", self.component)
        pid2, token2 = self.wait_for_app(old_token=token1)
        self.token = token2
        print(f"PASS: app relaunched with fresh session token (PID {pid2})")

        status, body = self.http("/api/notes", token=token2)
        notes = json.loads(body) if status == 200 else None
        persisted = next((note for note in (notes or []) if note.get("id") == self.note_id), None)
        if not persisted or persisted.get("body") != NOTE_BODY: raise RuntimeError("SQLite note not recovered after force-stop/relaunch.")
        print("PASS: SQLite note recovered after force-stop without reinstall or data clear")
        status, _ = self.http(f"/api/notes/{self.note_id}", "DELETE", token=token2)
        if status != 200: raise RuntimeError(f"Could not remove persistence fixture: HTTP {status}")
        self.note_id = None
        self.check_no_crash()
        print("RESULT: MEmu local-channel security and force-stop persistence checks PASSED")

    def cleanup(self):
        if self.note_id is not None and self.token:
            try: self.http(f"/api/notes/{self.note_id}", "DELETE", token=self.token)
            except Exception: pass
        if self.forwarded:
            try: self.adb_run("forward", "--remove", f"tcp:{self.forward_port}", check=False)
            except Exception: pass

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="Exact serial shown by adb devices -l.")
    parser.add_argument("--apk", required=True, type=Path, help="Debug APK from Android Actions artifact.")
    parser.add_argument("--package", default=DEFAULT_PACKAGE)
    parser.add_argument("--component", default=DEFAULT_COMPONENT)
    parser.add_argument("--remote-port", type=int, default=8765)
    parser.add_argument("--forward-port", type=int, default=18765)
    verifier = MEmuVerifier(parser.parse_args())
    try: verifier.run_all(); return 0
    except Exception as error: print(f"FAIL: {error}", file=sys.stderr); return 1
    finally: verifier.cleanup()

if __name__ == "__main__": raise SystemExit(main())
