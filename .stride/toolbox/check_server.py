"""Backend checks: start server/app.py on a throwaway data folder and exercise it with tools/sbw.py.

Usage: python .stride/toolbox/check_server.py <upload|read|media|portable>
Needs the local sample edit edits/ai-talk-sample and node on PATH.
Every request carries an agent token created on the throwaway data folder (task 384 added auth).
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SAMPLE_ID = "ai-talk-sample"
SAMPLE = os.path.join(ROOT, "edits", SAMPLE_ID)
NODE_EVAL = r"""
const fs=require('fs'),vm=require('vm');
const ctx={window:{}};vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);
process.stdout.write(JSON.stringify(ctx.window.EDIT));
"""


def fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


def local_edit():
    out = subprocess.run(["node", "-e", NODE_EVAL, os.path.join(SAMPLE, "edit.js")],
                         capture_output=True, check=True)
    return json.loads(out.stdout.decode("utf-8"))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Server:
    def __init__(self, data, use_env=False):
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        args = [sys.executable, os.path.join(ROOT, "server", "app.py"), "--port", str(self.port)]
        env = dict(os.environ)
        if use_env:
            env["SBW_DATA_DIR"] = data
        else:
            args += ["--data", data]
        self.proc = subprocess.Popen(args, cwd=ROOT, env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 15
        up = False
        while time.time() < deadline:
            try:
                urllib.request.urlopen(self.url + "/api/edits", timeout=1)
                up = True
                break
            except urllib.error.HTTPError:
                up = True  # any HTTP answer means the server is up (401 before sign-in)
                break
            except Exception:
                time.sleep(0.2)
        if not up:
            self.stop()
            fail("server did not answer /api/edits within 15 s")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "server", "app.py"),
                            "--data", data, "create-agent-token", "--name", "check-agent"],
                           capture_output=True)
        if r.returncode != 0:
            self.stop()
            fail("create-agent-token failed: " + r.stderr.decode("utf-8", "replace")[-300:])
        self.token = r.stdout.decode("utf-8").strip()

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def auth(srv):
    return {"Authorization": "Bearer " + srv.token}


def get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def get_json(url, headers=None):
    status, _, body = get(url, headers)
    return status, (json.loads(body.decode("utf-8")) if body else None)


def push(server):
    env = dict(os.environ)
    env["SBW_TOKEN"] = server.token
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sbw.py"),
                        "--server", server.url, "push", SAMPLE], cwd=ROOT, capture_output=True, env=env)
    if r.returncode != 0:
        fail("push failed: " + r.stderr.decode("utf-8", "replace")[-500:])


def with_server(fn, use_env=False):
    data = tempfile.mkdtemp(prefix="sbw-check-")
    srv = Server(data, use_env)
    try:
        fn(srv, data)
    finally:
        srv.stop()
        shutil.rmtree(data, ignore_errors=True)


def check_upload(srv, data):
    push(srv)
    status, body = get_json(f"{srv.url}/api/edits/{SAMPLE_ID}", auth(srv))
    if status != 200 or body.get("edit") != local_edit():
        fail("uploaded edit content differs from the local edit.js")
    push(srv)
    _, lst = get_json(f"{srv.url}/api/edits", auth(srv))
    if [e["id"] for e in lst["edits"]].count(SAMPLE_ID) != 1:
        fail("re-upload created a second entry")
    for rel in ["final.mp4"] + [f"frames/{f}" for f in os.listdir(os.path.join(SAMPLE, "frames"))]:
        st, _, b = get(f"{srv.url}/media/{SAMPLE_ID}/{rel}", auth(srv))
        if st != 200 or len(b) != os.path.getsize(os.path.join(SAMPLE, rel)):
            fail(f"media {rel} missing or wrong size")
    print("PASS upload")


def check_read(srv, data):
    push(srv)
    _, lst = get_json(f"{srv.url}/api/edits", auth(srv))
    entry = next((e for e in lst["edits"] if e["id"] == SAMPLE_ID), None)
    edit = local_edit()
    if not entry:
        fail("sample missing from list")
    for key in ("title", "status", "created", "updated", "duration", "shot_count"):
        if key not in entry:
            fail(f"list entry lacks {key}")
    if entry["title"] != edit["title"] or entry["shot_count"] != len(edit["shots"]) \
            or abs(entry["duration"] - edit["D"]) > 0.01:
        fail("list entry title/shot_count/duration wrong")
    status, body = get_json(f"{srv.url}/api/edits/no-such-edit", auth(srv))
    if status != 404 or "找不到" not in (body or {}).get("error", ""):
        fail("unknown edit does not return 404 with 找不到")
    print("PASS read")


def check_media(srv, data):
    push(srv)
    st, h, b = get(f"{srv.url}/media/{SAMPLE_ID}/frames/shot1.jpg", auth(srv))
    if st != 200 or not h.get("Content-Type", "").startswith("image/jpeg"):
        fail("frame not served as image/jpeg")
    st, h, b = get(f"{srv.url}/media/{SAMPLE_ID}/final.mp4",
                   {**auth(srv), "Range": "bytes=1000-1999"})
    with open(os.path.join(SAMPLE, "final.mp4"), "rb") as f:
        f.seek(1000)
        want = f.read(1000)
    if st != 206 or b != want or not h.get("Content-Range", "").startswith("bytes 1000-1999/"):
        fail("video range request not served as 206 with the right bytes")
    for bad in ["../../sbw.db", "..%2f..%2fsbw.db", "%2e%2e/%2e%2e/sbw.db", "..%5c..%5csbw.db"]:
        st, _, _ = get(f"{srv.url}/media/{SAMPLE_ID}/{bad}", auth(srv))
        if st == 200:
            fail(f"path outside the edit folder was served: {bad}")
    print("PASS media")


def check_portable():
    data = tempfile.mkdtemp(prefix="sbw-check-")
    moved = tempfile.mkdtemp(prefix="sbw-moved-")
    srv = Server(data)
    try:
        push(srv)
    finally:
        srv.stop()
    shutil.rmtree(moved)
    shutil.copytree(data, moved)
    shutil.rmtree(data, ignore_errors=True)
    srv2 = Server(moved, use_env=True)
    try:
        _, lst = get_json(f"{srv2.url}/api/edits", auth(srv2))
        st, _, _ = get(f"{srv2.url}/media/{SAMPLE_ID}/final.mp4",
                       {**auth(srv2), "Range": "bytes=0-99"})
        if SAMPLE_ID not in [e["id"] for e in lst["edits"]] or st != 206:
            fail("copied data folder lost the edit or its media")
    finally:
        srv2.stop()
        shutil.rmtree(moved, ignore_errors=True)
    print("PASS portable")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("upload", "read", "media", "portable"):
        fail("usage: check_server.py <upload|read|media|portable>")
    if not os.path.isdir(SAMPLE):
        fail("sample edit edits/ai-talk-sample is missing on this machine")
    which = sys.argv[1]
    if which == "portable":
        check_portable()
    else:
        with_server({"upload": check_upload, "read": check_read, "media": check_media}[which])


if __name__ == "__main__":
    main()
