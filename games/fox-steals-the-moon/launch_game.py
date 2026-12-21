"""Double-click entry point. Reuse this game only, never take over a port."""
import errno
import http.client
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import webbrowser

HOST, PORT = "127.0.0.1", 8781
ROOT = Path(__file__).resolve().parent
FIELDS = {"MOON_MODE", "MOON_BASE_URL", "MOON_MODEL", "MOON_CONTEXT_WINDOW", "MOON_TIMEOUT", "MOON_API_KEY"}
MARKER = b'<meta name="application-name" content="moonlit-arcade/fox-steals-the-moon">'
LEGACY_TITLE = "<title>偷月亮的狐狸 · 月牙镇夜游记</title>".encode()

def address():
    return f"http://{HOST}:{PORT}/"

def listener():
    """Return 'game', 'free', or 'other'; only local, never follow redirects."""
    con = http.client.HTTPConnection(HOST, PORT, timeout=0.6)
    try:
        con.connect()
    except ConnectionRefusedError:
        return "free"
    except OSError as ex:
        return "free" if ex.errno in (errno.ECONNREFUSED, 10061) else "other"
    try:
        con.request("GET", "/", headers={"Accept":"text/html","Connection":"close"})
        reply = con.getresponse()
        if reply.status == 200 and reply.getheader("Content-Type","").lower().startswith("text/html"):
            body = reply.read(32769)
            if MARKER in body or (LEGACY_TITLE in body and b'src="/game.js"' in body and b'src="/map.svg"' in body):
                return "game"
    except (OSError, http.client.HTTPException):
        pass
    finally:
        con.close()
    return "other"

def game_environment(folder, shell_env):
    """Read local data, not a script. Never echo a line or its value."""
    prepared = {k:v for k,v in shell_env.items() if not k.upper().startswith("MOON_")}
    try:
        local = (folder / "model.local.env").read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {**prepared, "MOON_MODE":"offline"}
    for i, line in enumerate(local.splitlines(),1):
        q = line.strip()
        if not q or q.startswith("#"):
            continue
        match = re.fullmatch(r"(?:export\s+)?([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(.*)",q)
        if not match:
            raise ValueError(f"model.local.env: invalid assignment on line {i}.")
        field, value = match.groups()
        if field not in FIELDS:
            continue
        if value.startswith(("'",'"')):
            end = value.find(value[0],1)
            if end < 0 or (value[end+1:].strip() and not value[end+1:].lstrip().startswith("#")):
                raise ValueError(f"model.local.env: unmatched quotes on line {i}.")
            value = value[1:end]
        else:
            value = re.split(r"\s+#",value,maxsplit=1)[0].strip()
        if "\x00" in value:
            raise ValueError(f"model.local.env: invalid value on line {i}.")
        prepared[field] = value
    if prepared.setdefault("MOON_MODE","offline").lower() not in ("offline","live"):
        raise ValueError("model.local.env: MOON_MODE must be live or offline.")
    return prepared

def report(message):
    print(message, flush=True)

def open_game():
    url = address()
    try:
        opened = webbrowser.open(url)
    except (OSError,webbrowser.Error):
        opened = False
    if not opened:
        report("Open this address in your browser: " + url)

def main():
    status = listener()
    if status == "game":
        open_game()
        return 0
    if status != "free":
        report(f"Port {PORT} is in use by another program or is unavailable. Nothing was stopped. Close the other program yourself, then try again.")
        return 1
    try:
        env = game_environment(ROOT,os.environ)
    except (OSError,ValueError):
        report("Cannot read model.local.env. Check that it is UTF-8 and uses NAME=VALUE lines. Its contents were not printed.")
        return 1
    proc = None
    try:
        proc = subprocess.Popen([sys.executable, "-u", str(ROOT/"app.py"), "--port", str(PORT)],
                                cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 8
        while time.monotonic() < end:
            status = listener()
            if status == "game":
                # A concurrent, successful launch is safe to reuse, not stopped from here.
                open_game()
                if proc.poll() is not None:
                    return 0
                report("Fox game is open. Keep this window open while playing; Ctrl+C stops this game.")
                return proc.wait()
            if status == "other":
                report(f"Port {PORT} is in use by another program or is unavailable. Nothing else was stopped.")
                return 1
            if proc.poll() is not None:
                report(f"The game could not start on port {PORT}. Check that the port is free and model.local.env settings are valid.")
                return 1
            time.sleep(0.1)
        report(f"The game did not become ready on port {PORT}. Check your game folder and try again.")
        return 1
    except KeyboardInterrupt:
        return 0
    except OSError:
        report("The game could not start. Check the installed Python and your game folder.")
        return 1
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=3)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()

if __name__ == "__main__":
    raise SystemExit(main())
