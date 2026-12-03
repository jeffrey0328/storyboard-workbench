"""分镜工作台后台：剪辑列表、单条剪辑内容与媒体文件，数据全部放在一个数据文件夹里。

启动：python server/app.py [--data DIR] [--host 127.0.0.1] [--port 8790]
没给 --data 时读环境变量 SBW_DATA_DIR。只用 Python 标准库。
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EDIT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")
CONTENT_TYPES = {
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".wav": "audio/wav",
}
CHUNK = 64 * 1024


def today():
    return time.strftime("%Y-%m-%d")


class Store:
    def __init__(self, data_dir):
        self.data_dir = os.path.realpath(data_dir)
        self.db_path = os.path.join(self.data_dir, "sbw.db")
        os.makedirs(os.path.join(self.data_dir, "edits"), exist_ok=True)
        con = self.connect()
        con.execute(
            "CREATE TABLE IF NOT EXISTS edits ("
            "id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT, "
            "created TEXT, updated TEXT, "
            "pinned INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0)"
        )
        con.commit()
        con.close()

    def connect(self):
        return sqlite3.connect(self.db_path)

    def edit_dir(self, edit_id):
        return os.path.join(self.data_dir, "edits", edit_id)

    def edit_json_path(self, edit_id):
        return os.path.join(self.edit_dir(edit_id), "edit.json")

    def media_base(self, edit_id):
        return os.path.join(self.edit_dir(edit_id), "media")

    def read_edit_json(self, edit_id):
        try:
            with open(self.edit_json_path(edit_id), "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def write_edit_json(self, edit_id, edit):
        d = self.edit_dir(edit_id)
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d, suffix=".json.tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(edit, f, ensure_ascii=False)
            os.replace(tmp, self.edit_json_path(edit_id))
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def safe_media_path(self, edit_id, segments):
        """Resolve a relative media path; return the absolute path only if it stays inside the media folder."""
        if not segments or any(s in ("", ".", "..") for s in segments):
            return None
        base = os.path.realpath(self.media_base(edit_id))
        target = os.path.realpath(os.path.join(base, *segments))
        if target == base or target.startswith(base + os.sep):
            return target
        return None


class Handler(BaseHTTPRequestHandler):
    store = None
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def path_segments(self):
        raw = urllib.parse.urlsplit(self.path).path
        raw = urllib.parse.unquote(raw).replace("\\", "/")
        if not raw.startswith("/"):
            return None
        segs = raw[1:].split("/")
        if any(s == "" for s in segs):
            return None
        return segs

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def do_GET(self):
        segs = self.path_segments()
        if segs is not None and segs[:2] == ["api", "edits"]:
            if len(segs) == 2:
                return self.list_edits()
            if len(segs) == 3:
                edit_id = segs[2]
                if not EDIT_ID_RE.match(edit_id):
                    return self.send_json(400, {"error": "剪辑编号不合法"})
                return self.get_edit(edit_id)
        elif segs is not None and segs[0] == "media" and len(segs) >= 3:
            edit_id = segs[1]
            if not EDIT_ID_RE.match(edit_id):
                return self.send_json(400, {"error": "剪辑编号不合法"})
            return self.get_media(edit_id, segs[2:])
        return self.send_json(404, {"error": "找不到"})

    def do_PUT(self):
        segs = self.path_segments()
        if segs is not None and segs[:2] == ["api", "edits"] and len(segs) >= 4:
            edit_id = segs[2]
            if not EDIT_ID_RE.match(edit_id):
                return self.send_json(400, {"error": "剪辑编号不合法"})
            if segs[3] == "data" and len(segs) == 4:
                return self.put_data(edit_id)
            if segs[3] == "media":
                return self.put_media(edit_id, segs[4:])
        return self.send_json(404, {"error": "找不到"})

    def list_edits(self):
        con = self.store.connect()
        try:
            rows = con.execute(
                "SELECT id, title, status, created, updated FROM edits"
                " ORDER BY updated DESC, id ASC"
            ).fetchall()
        finally:
            con.close()
        edits = []
        for edit_id, title, status, created, updated in rows:
            data = self.store.read_edit_json(edit_id)
            if data is None:
                duration, shot_count = None, 0
            else:
                duration = data.get("D")
                shots = data.get("shots")
                shot_count = len(shots) if isinstance(shots, list) else 0
            edits.append({
                "id": edit_id, "title": title, "status": status,
                "created": created, "updated": updated,
                "duration": duration, "shot_count": shot_count,
            })
        return self.send_json(200, {"edits": edits})

    def get_edit(self, edit_id):
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT title, status, created, updated FROM edits WHERE id = ?",
                (edit_id,),
            ).fetchone()
        finally:
            con.close()
        if row is None:
            return self.send_json(404, {"error": "找不到这条剪辑"})
        return self.send_json(200, {
            "id": edit_id, "title": row[0], "status": row[1],
            "created": row[2], "updated": row[3],
            "edit": self.store.read_edit_json(edit_id),
        })

    def edit_exists(self, edit_id):
        con = self.store.connect()
        try:
            return con.execute("SELECT 1 FROM edits WHERE id = ?", (edit_id,)).fetchone() is not None
        finally:
            con.close()

    def put_data(self, edit_id):
        raw = self.read_body()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.send_json(400, {"error": "请求体不是合法的 JSON"})
        if not isinstance(payload, dict):
            return self.send_json(400, {"error": "请求体不是合法的 JSON"})
        edit = payload.get("edit")
        title = payload.get("title")
        if not title and isinstance(edit, dict):
            title = edit.get("title")
        title = str(title or "").strip()
        if not title:
            return self.send_json(400, {"error": "缺少标题"})
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT status, created, updated FROM edits WHERE id = ?", (edit_id,)
            ).fetchone()
            if row is None:
                status = payload.get("status") or "规划中"
                created = payload.get("created") or today()
                updated = payload.get("updated") or today()
            else:
                status = payload.get("status") or row[0]
                created = payload.get("created") or row[1]
                updated = payload.get("updated") or row[2]
            con.execute(
                "INSERT INTO edits (id, title, status, created, updated) VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT(id) DO UPDATE SET title = excluded.title,"
                " status = excluded.status, created = excluded.created, updated = excluded.updated",
                (edit_id, title, status, created, updated),
            )
            con.commit()
        finally:
            con.close()
        if edit is not None:
            self.store.write_edit_json(edit_id, edit)
        return self.get_edit(edit_id)

    def drain_body(self):
        remaining = int(self.headers.get("Content-Length") or 0)
        while remaining > 0:
            buf = self.rfile.read(min(CHUNK, remaining))
            if not buf:
                break
            remaining -= len(buf)

    def put_media(self, edit_id, segments):
        target = self.store.safe_media_path(edit_id, segments)
        if target is None:
            self.drain_body()
            return self.send_json(404, {"error": "找不到"})
        if not self.edit_exists(edit_id):
            self.drain_body()
            return self.send_json(404, {"error": "找不到这条剪辑"})
        length = int(self.headers.get("Content-Length") or 0)
        folder = os.path.dirname(target)
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".upload.tmp")
        written = 0
        try:
            with os.fdopen(fd, "wb") as out:
                remaining = length
                while remaining > 0:
                    buf = self.rfile.read(min(CHUNK, remaining))
                    if not buf:
                        break
                    out.write(buf)
                    written += len(buf)
                    remaining -= len(buf)
            if written != length:
                return self.send_json(400, {"error": "上传数据不完整"})
            os.replace(tmp, target)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return self.send_json(200, {"ok": True, "size": written})

    def get_media(self, edit_id, segments):
        target = self.store.safe_media_path(edit_id, segments)
        if target is None or not os.path.isfile(target):
            return self.send_json(404, {"error": "找不到"})
        total = os.path.getsize(target)
        ctype = CONTENT_TYPES.get(os.path.splitext(target)[1].lower(), "application/octet-stream")
        code = 200
        start, end = 0, total - 1
        range_hdr = self.headers.get("Range")
        if range_hdr:
            parsed = self.parse_range(range_hdr, total)
            if parsed is None:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % total)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            code = 206
            start, end = parsed
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, total))
        self.end_headers()
        try:
            with open(target, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    buf = f.read(min(CHUNK, remaining))
                    if not buf:
                        break
                    self.wfile.write(buf)
                    remaining -= len(buf)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    @staticmethod
    def parse_range(value, total):
        m = RANGE_RE.match(value.strip())
        if not m or total == 0:
            return None
        s, e = m.group(1), m.group(2)
        if s and e:
            start, end = int(s), int(e)
        elif s:
            start, end = int(s), total - 1
        else:
            return None
        if start > end or start >= total:
            return None
        return start, min(end, total - 1)


def main():
    ap = argparse.ArgumentParser(description="分镜工作台后台")
    ap.add_argument("--data", help="数据文件夹（缺省读环境变量 SBW_DATA_DIR）")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args()
    data_dir = args.data or os.environ.get("SBW_DATA_DIR")
    if not data_dir:
        print("错误：未指定数据文件夹，请用 --data 指定，或设置环境变量 SBW_DATA_DIR", file=sys.stderr)
        sys.exit(2)
    store = Store(data_dir)
    Handler.store = store
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print("后台已启动 http://%s:%d 数据文件夹 %s" % (args.host, args.port, store.data_dir))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
