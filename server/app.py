"""分镜工作台后台：剪辑列表、单条剪辑内容与媒体文件，加账号、邀请与角色权限。

启动：python server/app.py [--data DIR] [--host 127.0.0.1] [--port 8790] [serve|create-owner|create-agent-token] [--name 名字]
没给 --data 时读环境变量 SBW_DATA_DIR。只用 Python 标准库。
"""
import argparse
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from storyboard import finite_num, storyboard_media, valid_media_path

EDIT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")
CONTENT_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".wav": "audio/wav",
}
PAGE_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
PAGE_FILES = {
    "/": "index.html",
    **{"/" + name: name for name in (
        "index.html", "edit.html",
        # 应用安装（任务 409）：manifest、service worker 与图标都是公开静态文件。
        "manifest.webmanifest", "sw.js",
        "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png",
        "base.css", "auth.css", "home.css", "edit.css", "m-auth.css", "m-home.css", "m-edit.css",
        "api.js", "ui.js", "home.js", "mhome.js", "mauth.js", "edit.js", "cards.js",
        "notes.js", "sheet.js", "drag.js", "wheel.js", "split.js", "medit.js",
        "sfx/card.wav", "sfx/tick.wav", "sfx/whoosh.wav",
    )},
}
PAGE_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".wav": "audio/wav",
    ".webmanifest": "application/manifest+json",
    ".png": "image/png",
}
CHUNK = 64 * 1024
SESSION_COOKIE = "sbw_session"
SESSION_TTL = 30 * 86400
INVITE_TTL = 7 * 86400
# 头像（任务 439）：只存数据文件夹的 avatars/，限 png/jpeg/webp、限 2 MB。
AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_TYPES = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}

# method + path pattern -> allowed roles; "*" is one segment, trailing "..." is one or more; first hit wins
PERMISSIONS = [
    ("GET", ["api", "auth", "me"], ("owner", "invited", "agent")),
    ("PATCH", ["api", "auth", "me"], ("owner", "invited")),
    ("POST", ["api", "auth", "password"], ("owner", "invited")),
    # 头像（任务 439）：登录的账号都能传自己的、读别人的。
    ("PUT", ["api", "auth", "avatar"], ("owner", "invited")),
    ("GET", ["api", "auth", "avatar", "*"], ("owner", "invited")),
    ("GET", ["api", "edits"], ("owner", "invited", "agent", "agent_member")),
    ("GET", ["api", "edits", "*"], ("owner", "invited", "agent", "agent_member")),
    ("GET", ["media", "*", "..."], ("owner", "invited", "agent", "agent_member")),
    ("PUT", ["api", "edits", "*", "data"], ("owner", "agent")),
    ("PUT", ["api", "edits", "*", "media", "..."], ("owner", "agent")),
    ("POST", ["api", "invites"], ("owner",)),
    ("GET", ["api", "invitees"], ("owner",)),
    ("PATCH", ["api", "invitees", "*"], ("owner",)),
    ("DELETE", ["api", "invitees", "*"], ("owner",)),
    ("POST", ["api", "invites", "*", "revoke"], ("owner",)),
    ("POST", ["api", "edits"], ("owner", "agent")),
    ("PATCH", ["api", "edits", "*"], ("owner",)),
    ("POST", ["api", "edits", "*", "restore"], ("owner", "agent")),
    ("PUT", ["api", "edits", "*", "shots", "*"], ("owner", "agent")),
    ("POST", ["api", "edits", "*", "review"], ("owner", "invited")),
    ("GET", ["api", "edits", "*", "members"], ("owner",)),
    ("PATCH", ["api", "edits", "*", "members", "*"], ("owner",)),
    ("DELETE", ["api", "edits", "*", "members", "*"], ("owner",)),
    ("POST", ["api", "edits", "*", "submit"], ("owner", "agent")),
    ("GET", ["api", "edits", "*", "comments"], ("owner", "invited", "agent", "agent_member")),
    ("POST", ["api", "edits", "*", "comments"], ("owner", "invited", "agent_member")),
    ("POST", ["api", "edits", "*", "comments", "send"], ("owner", "invited", "agent_member")),
    ("PATCH", ["api", "edits", "*", "comments", "*"], ("agent", "agent_member")),
    ("POST", ["api", "agents"], ("owner",)),
    ("GET", ["api", "agents"], ("owner",)),
    ("PATCH", ["api", "agents", "*"], ("owner",)),
    ("DELETE", ["api", "agents", "*"], ("owner",)),
    ("GET", ["api", "comments", "wait"], ("agent",)),
]
DEFAULT_ALLOWED = ("owner", "agent")
COMMENT_STATUSES = ("待处理", "已处理", "需要你回答")
COMMENT_COLS = ("id, edit_id, shot, text, author, state, status, question, created, sent_at")
STORYBOARD_CHECK = "X-SBW-Storyboard-Workflow"


def comment_obj(row):
    return {
        "id": row[0], "edit_id": row[1], "shot": row[2], "text": row[3],
        "author": row[4], "state": row[5], "status": row[6],
        "question": row[7], "created": row[8], "sent_at": row[9],
    }


def match_pattern(pattern, segs):
    for i, part in enumerate(pattern):
        if part == "...":
            return len(segs) > i
        if i >= len(segs):
            return False
        if part != "*" and part != segs[i]:
            return False
    return len(segs) == len(pattern)


def token_hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password):
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return "scrypt$16384$8$1$%s$%s" % (salt.hex(), dk.hex())


def verify_password(stored, password):
    parts = str(stored or "").split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        want = bytes.fromhex(parts[5])
        dk = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(parts[4]),
                            n=int(parts[1]), r=int(parts[2]), p=int(parts[3]), dklen=len(want))
    except ValueError:
        return False
    return hmac.compare_digest(dk, want)


def today():
    return time.strftime("%Y-%m-%d")


def avatar_ext(raw):
    """按文件头判断头像图片类型；不是 png/jpeg/webp 时返回 None。"""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


class Store:
    def __init__(self, data_dir):
        self.data_dir = os.path.realpath(data_dir)
        self.db_path = os.path.join(self.data_dir, "sbw.db")
        os.makedirs(os.path.join(self.data_dir, "edits"), exist_ok=True)
        # 头像随数据文件夹走（任务 439）：拷走数据文件夹即带走头像。
        os.makedirs(os.path.join(self.data_dir, "avatars"), exist_ok=True)
        con = self.connect()
        con.execute(
            "CREATE TABLE IF NOT EXISTS edits ("
            "id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT, "
            "created TEXT, updated TEXT, "
            "pinned INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, "
            "role TEXT NOT NULL, pw_hash TEXT NOT NULL, created INTEGER)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS agent_tokens ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
            "token_hash TEXT NOT NULL UNIQUE, created INTEGER)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS invites ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, "
            "created_by INTEGER, created INTEGER, expires INTEGER, used INTEGER, used_by INTEGER)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS sessions ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, "
            "user_id INTEGER, created INTEGER, expires INTEGER)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS comments ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, edit_id TEXT NOT NULL, "
            "shot INTEGER NOT NULL, text TEXT NOT NULL, user_id INTEGER NOT NULL, "
            "author TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'draft', "
            "status TEXT, question TEXT, created INTEGER NOT NULL, sent_at INTEGER)"
        )
        con.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_comments_draft "
            "ON comments(user_id, edit_id, shot) WHERE state='draft'"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS comment_cursors ("
            "token_hash TEXT PRIMARY KEY, last_id INTEGER NOT NULL DEFAULT 0, updated INTEGER)"
        )
        # 旧数据文件夹升级：SQLite 的 ALTER 没有 IF NOT EXISTS，先查列再补。
        user_cols = {row[1] for row in con.execute("PRAGMA table_info(users)")}
        if "access" not in user_cols:
            con.execute("ALTER TABLE users ADD COLUMN access TEXT NOT NULL DEFAULT 'all'")
        if "origin" not in user_cols:
            con.execute("ALTER TABLE users ADD COLUMN origin TEXT NOT NULL DEFAULT 'invite'")
        if "inviter_id" not in user_cols:
            con.execute("ALTER TABLE users ADD COLUMN inviter_id INTEGER")
        if "avatar" not in user_cols:
            con.execute("ALTER TABLE users ADD COLUMN avatar TEXT")
        edit_cols = {row[1] for row in con.execute("PRAGMA table_info(edits)")}
        if "owner_id" not in edit_cols:
            con.execute("ALTER TABLE edits ADD COLUMN owner_id INTEGER")
        token_cols = {row[1] for row in con.execute("PRAGMA table_info(agent_tokens)")}
        if "owner_id" not in token_cols:
            con.execute("ALTER TABLE agent_tokens ADD COLUMN owner_id INTEGER")
        invite_cols = {row[1] for row in con.execute("PRAGMA table_info(invites)")}
        if "revoked" not in invite_cols:
            con.execute("ALTER TABLE invites ADD COLUMN revoked INTEGER")
        con.execute(
            "CREATE TABLE IF NOT EXISTS edit_grants ("
            "user_id INTEGER NOT NULL, edit_id TEXT NOT NULL, "
            "level TEXT NOT NULL DEFAULT 'review', PRIMARY KEY (user_id, edit_id))"
        )
        grant_cols = {row[1] for row in con.execute("PRAGMA table_info(edit_grants)")}
        if "level" not in grant_cols:
            # 旧数据文件夹升级：已有的勾选授予默认转为可审阅。
            con.execute("ALTER TABLE edit_grants ADD COLUMN level TEXT NOT NULL DEFAULT 'review'")
        con.execute(
            "CREATE TABLE IF NOT EXISTS invite_edits ("
            "invite_id INTEGER NOT NULL, edit_id TEXT NOT NULL, PRIMARY KEY (invite_id, edit_id))"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS agent_members ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, name TEXT, "
            "token_hash TEXT NOT NULL UNIQUE, callback_url TEXT, secret TEXT, created INTEGER)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS agent_member_grants ("
            "member_id INTEGER NOT NULL, edit_id TEXT NOT NULL, PRIMARY KEY (member_id, edit_id))"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS callback_queue ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, member_id INTEGER, comment_id INTEGER, "
            "payload TEXT, created INTEGER, delivered INTEGER, "
            "attempts INTEGER NOT NULL DEFAULT 0, next_attempt INTEGER, "
            "UNIQUE (member_id, comment_id))"
        )
        # 旧数据归原主人：部署时用命令建的第一个主人。库里还没有主人时留空，下一次启动再补。
        original = con.execute(
            "SELECT id FROM users WHERE role = 'owner' ORDER BY id LIMIT 1").fetchone()
        if original is not None:
            con.execute("UPDATE edits SET owner_id = ? WHERE owner_id IS NULL", (original[0],))
            con.execute(
                "UPDATE users SET inviter_id = ? WHERE role = 'invited' AND inviter_id IS NULL",
                (original[0],))
            con.execute("UPDATE agent_tokens SET owner_id = ? WHERE owner_id IS NULL",
                        (original[0],))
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
        if not segments or not all(valid_media_path(s) for s in segments):
            return None
        expected_base = self.media_base(edit_id)
        base = os.path.realpath(expected_base)
        if os.path.normcase(base) != os.path.normcase(expected_base):
            return None
        target = os.path.realpath(os.path.join(base, *segments))
        if target.startswith(base + os.sep):
            return target
        return None


class Handler(BaseHTTPRequestHandler):
    store = None
    identity = None
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj, resp_headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        for name, value in resp_headers or ():
            self.send_header(name, value)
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

    def read_json_body(self):
        try:
            payload = json.loads(self.read_body().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def get_cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            key, _, value = part.strip().partition("=")
            if key == name:
                return value
        return ""

    def reject(self, code, msg):
        if int(self.headers.get("Content-Length") or 0) > 0:
            self.drain_body()
        self.send_json(code, {"error": msg})

    def is_public(self, method, segs):
        if method == "POST" and segs in (["api", "auth", "login"], ["api", "auth", "logout"],
                                         ["api", "auth", "register"]):
            return True
        if segs[:2] == ["api", "invites"]:
            if method == "GET" and len(segs) == 3:
                return True
            if method == "POST" and len(segs) == 4 and segs[3] == "redeem":
                return True
        return False

    def resolve_identity(self):
        auth = self.headers.get("Authorization") or ""
        if auth.startswith("Bearer "):
            th = token_hash(auth[7:].strip())
            con = self.store.connect()
            try:
                row = con.execute(
                    "SELECT name, owner_id FROM agent_tokens WHERE token_hash = ?", (th,)
                ).fetchone()
                if row is not None:
                    return {"role": "agent", "name": row[0], "owner_id": row[1]}
                row = con.execute(
                    "SELECT id, name, owner_id FROM agent_members WHERE token_hash = ?", (th,)
                ).fetchone()
            finally:
                con.close()
            if row is None:
                self.reject(401, "Agent 口令不对")
                return None
            return {"role": "agent_member", "name": row[1], "member_id": row[0],
                    "owner_id": row[2]}
        token = self.get_cookie(SESSION_COOKIE)
        if token:
            con = self.store.connect()
            try:
                row = con.execute(
                    "SELECT users.id, users.name, users.role, sessions.expires, users.access"
                    " FROM sessions JOIN users ON users.id = sessions.user_id"
                    " WHERE sessions.token_hash = ?",
                    (token_hash(token),),
                ).fetchone()
            finally:
                con.close()
            if row and row[3] and row[3] > int(time.time()):
                return {"role": row[2], "name": row[1], "user_id": row[0], "access": row[4]}
        self.reject(401, "请先登录")
        return None

    def gate(self, method):
        segs = self.path_segments()
        if segs is not None and self.is_public(method, segs):
            self.identity = None
            return True
        allowed = DEFAULT_ALLOWED
        if segs is not None:
            for m, pattern, roles in PERMISSIONS:
                if m == method and match_pattern(pattern, segs):
                    allowed = roles
                    break
        identity = self.resolve_identity()
        if identity is None:
            return False
        if identity["role"] not in allowed:
            self.reject(403, "没有权限")
            return False
        self.identity = identity
        return True

    def session_cookie(self, token, max_age=SESSION_TTL):
        return "%s=%s; HttpOnly; Path=/; Max-Age=%d; SameSite=Lax" % (
            SESSION_COOKIE, token, max_age)

    def create_session(self, con, user_id, now):
        token = secrets.token_urlsafe(32)
        con.execute(
            "INSERT INTO sessions (token_hash, user_id, created, expires) VALUES (?, ?, ?, ?)",
            (token_hash(token), user_id, now, now + SESSION_TTL),
        )
        return token

    def auth_login(self):
        payload = self.read_json_body()
        name = str(payload.get("name") or "").strip()
        password = payload.get("password")
        password = password if isinstance(password, str) else ""
        if not name or not password:
            return self.send_json(400, {"error": "请输入名字和密码"})
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT id, name, role, pw_hash, avatar FROM users WHERE name = ?", (name,)
            ).fetchone()
            if row is None or not verify_password(row[3], password):
                return self.send_json(401, {"error": "名字或密码不对"})
            now = int(time.time())
            token = self.create_session(con, row[0], now)
            con.commit()
        finally:
            con.close()
        user = {"name": row[1], "role": row[2], "user_id": row[0]}
        if row[4]:
            user["avatar"] = row[4]
        return self.send_json(200, {"user": user},
                              [("Set-Cookie", self.session_cookie(token))])

    def auth_logout(self):
        token = self.get_cookie(SESSION_COOKIE)
        if token:
            con = self.store.connect()
            try:
                con.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
                con.commit()
            finally:
                con.close()
        return self.send_json(200, {"ok": True},
                              [("Set-Cookie", self.session_cookie("", 0))])

    def auth_register(self):
        payload = self.read_json_body()
        name = str(payload.get("name") or "").strip()
        password = payload.get("password")
        password = password if isinstance(password, str) else ""
        if not name:
            return self.send_json(400, {"error": "请填显示名和密码"})
        if len(password) < 8:
            return self.send_json(400, {"error": "密码至少 8 位"})
        con = self.store.connect()
        try:
            if con.execute("SELECT 1 FROM users WHERE name = ?", (name,)).fetchone():
                return self.send_json(400, {"error": "这个名字已经有人用了"})
            now = int(time.time())
            cur = con.execute(
                "INSERT INTO users (name, role, pw_hash, created, origin)"
                " VALUES (?, 'owner', ?, ?, 'register')",
                (name, hash_password(password), now),
            )
            session_token = self.create_session(con, cur.lastrowid, now)
            con.commit()
        except sqlite3.IntegrityError:
            con.rollback()
            return self.send_json(400, {"error": "这个名字已经有人用了"})
        finally:
            con.close()
        return self.send_json(200, {"user": {"name": name, "role": "owner",
                                             "user_id": cur.lastrowid}},
                              [("Set-Cookie", self.session_cookie(session_token))])

    def auth_me(self):
        identity = self.identity
        user = {"name": identity["name"], "role": identity["role"]}
        if identity.get("user_id") is not None:
            user["user_id"] = identity["user_id"]
            con = self.store.connect()
            try:
                row = con.execute("SELECT avatar FROM users WHERE id = ?",
                                  (user["user_id"],)).fetchone()
            finally:
                con.close()
            if row and row[0]:
                user["avatar"] = row[0]
        return self.send_json(200, {"user": user})

    def auth_rename(self):
        identity = self.identity
        payload = self.read_json_body()
        name = str(payload.get("name") or "").strip()
        if not name:
            return self.send_json(400, {"error": "请填显示名"})
        con = self.store.connect()
        try:
            if con.execute("SELECT 1 FROM users WHERE name = ? AND id != ?",
                           (name, identity["user_id"])).fetchone():
                return self.send_json(400, {"error": "这个名字已经有人用了"})
            con.execute("UPDATE users SET name = ? WHERE id = ?",
                        (name, identity["user_id"]))
            con.execute("UPDATE comments SET author = ? WHERE user_id = ?",
                        (name, identity["user_id"]))
            con.commit()
        except sqlite3.IntegrityError:
            con.rollback()
            return self.send_json(400, {"error": "这个名字已经有人用了"})
        finally:
            con.close()
        return self.send_json(200, {"user": {
            "name": name, "role": identity["role"]}})

    def auth_password(self):
        identity = self.identity
        payload = self.read_json_body()
        old_password = payload.get("old_password")
        new_password = payload.get("new_password")
        if not isinstance(old_password, str) or not isinstance(new_password, str):
            return self.send_json(400, {"error": "请输入旧密码和新密码"})
        if len(new_password) < 8:
            return self.send_json(400, {"error": "密码至少 8 位"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT pw_hash FROM users WHERE id = ?",
                              (identity["user_id"],)).fetchone()
            if row is None or not verify_password(row[0], old_password):
                return self.send_json(400, {"error": "旧密码不对"})
            con.execute("UPDATE users SET pw_hash = ? WHERE id = ?",
                        (hash_password(new_password), identity["user_id"]))
            con.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                        (identity["user_id"], token_hash(self.get_cookie(SESSION_COOKIE))))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True})

    def avatar_put(self):
        """登录账号上传自己的头像（任务 439）：收 base64（data URL 或纯 base64），
        限 png/jpeg/webp、限 2 MB，按文件头认类型，存进数据文件夹 avatars/<uid>.<ext>。"""
        identity = self.identity or {}
        uid = identity.get("user_id")
        if uid is None:
            return self.send_json(400, {"error": "只有登录的账号能设置头像"})
        payload = self.read_json_body()
        data = payload.get("data")
        if not isinstance(data, str) or not data:
            return self.send_json(400, {"error": "请上传头像图片"})
        declared = None
        raw = data
        m = re.match(r"data:image/(png|jpe?g|webp);base64,", data)
        if m:
            raw = data[m.end():]
            declared = "jpeg" if m.group(1) in ("jpeg", "jpg") else m.group(1)
        elif data.startswith("data:") and "," in data:
            raw = data.split(",", 1)[1]
        try:
            raw = base64.b64decode(raw, validate=True)
        except ValueError:
            return self.send_json(400, {"error": "图片数据不合法"})
        if not raw:
            return self.send_json(400, {"error": "请上传头像图片"})
        if len(raw) > AVATAR_MAX_BYTES:
            return self.send_json(400, {"error": "头像太大，请换一张 2 MB 以内的图片"})
        ext = avatar_ext(raw)
        if ext is None or (declared is not None and declared != ext):
            return self.send_json(400, {"error": "头像只支持 PNG、JPEG 或 WebP 图片"})
        d = os.path.join(self.store.data_dir, "avatars")
        os.makedirs(d, exist_ok=True)
        # 先清掉同一账号旧格式的头像，再原子写入新的。
        for old in os.listdir(d):
            if old.startswith("%d." % uid):
                try:
                    os.remove(os.path.join(d, old))
                except OSError:
                    pass
        fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
            os.replace(tmp, os.path.join(d, "%d.%s" % (uid, ext)))
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        con = self.store.connect()
        try:
            con.execute("UPDATE users SET avatar = ? WHERE id = ?", (ext, uid))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True, "avatar": ext})

    def avatar_get(self, uid_raw):
        """读取某个账号的头像（任务 439）：登录即可读；没设置或文件不在时 404。"""
        try:
            uid = int(str(uid_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个用户的头像"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT avatar FROM users WHERE id = ?", (uid,)).fetchone()
        finally:
            con.close()
        if row is None or not row[0]:
            return self.send_json(404, {"error": "还没有设置头像"})
        ext = row[0]
        try:
            with open(os.path.join(self.store.data_dir, "avatars", "%d.%s" % (uid, ext)), "rb") as f:
                body = f.read()
        except OSError:
            return self.send_json(404, {"error": "头像文件不存在"})
        self.send_response(200)
        self.send_header("Content-Type", AVATAR_TYPES.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=60")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def check_grant_edits(self, edits):
        """逐项检查勾选的剪辑：编号合法、剪辑存在、属于本人。不合格时已回错误并返回 False。"""
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            for edit_id in edits:
                if not isinstance(edit_id, str) or not EDIT_ID_RE.match(edit_id):
                    self.send_json(400, {"error": "剪辑编号不合法"})
                    return False
                row = con.execute("SELECT owner_id FROM edits WHERE id = ?",
                                  (edit_id,)).fetchone()
                if row is None:
                    self.send_json(400, {"error": "找不到这条剪辑"})
                    return False
                if row[0] != uid:
                    self.send_json(400, {"error": "只能勾选自己的剪辑"})
                    return False
        finally:
            con.close()
        return True

    def invite_create(self):
        now = int(time.time())
        payload = self.read_json_body()
        picks = payload.get("edits")
        selected = None
        if picks is not None:
            # 带勾选的邀请：必须是非空列表，每一条都得是本人的剪辑。
            if not isinstance(picks, list) or not picks:
                return self.send_json(400, {"error": "请勾选对方能看的剪辑"})
            if not self.check_grant_edits(picks):
                return
            selected = list(dict.fromkeys(picks))
        token = secrets.token_urlsafe(32)
        con = self.store.connect()
        try:
            cur = con.execute(
                "INSERT INTO invites (token_hash, created_by, created, expires) VALUES (?, ?, ?, ?)",
                (token_hash(token), (self.identity or {}).get("user_id"), now, now + INVITE_TTL),
            )
            for edit_id in selected or ():
                con.execute("INSERT INTO invite_edits (invite_id, edit_id) VALUES (?, ?)",
                            (cur.lastrowid, edit_id))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"token": token, "expires_at": now + INVITE_TTL,
                                    "edits": selected})

    def invite_lookup(self, con, token):
        return con.execute(
            "SELECT used, expires, created_by, revoked FROM invites WHERE token_hash = ?",
            (token_hash(token),)
        ).fetchone()

    def invite_status(self, token):
        con = self.store.connect()
        try:
            row = self.invite_lookup(con, token)
        finally:
            con.close()
        if row is None:
            return self.send_json(404, {"error": "邀请链接不存在"})
        if row[0] is not None:
            return self.send_json(410, {"error": "邀请链接已被使用"})
        if row[3] is not None:
            return self.send_json(410, {"error": "邀请链接已失效"})
        if row[1] <= int(time.time()):
            return self.send_json(410, {"error": "邀请链接已过期"})
        return self.send_json(200, {"valid": True})

    def invite_redeem(self, token):
        payload = self.read_json_body()
        name = str(payload.get("name") or "").strip()
        password = payload.get("password")
        password = password if isinstance(password, str) else ""
        if not name:
            return self.send_json(400, {"error": "请填显示名和密码"})
        if len(password) < 8:
            return self.send_json(400, {"error": "密码至少 8 位"})
        th = token_hash(token)
        con = self.store.connect()
        try:
            if con.execute("SELECT 1 FROM users WHERE name = ?", (name,)).fetchone():
                return self.send_json(400, {"error": "这个名字已经有人用了"})
            row = self.invite_lookup(con, token)
            if row is None:
                return self.send_json(404, {"error": "邀请链接不存在"})
            if row[0] is not None:
                return self.send_json(410, {"error": "邀请链接已被使用"})
            if row[3] is not None:
                return self.send_json(410, {"error": "邀请链接已失效"})
            now = int(time.time())
            if row[1] <= now:
                return self.send_json(410, {"error": "邀请链接已过期"})
            cur = con.execute(
                "INSERT INTO users (name, role, pw_hash, created, inviter_id)"
                " VALUES (?, 'invited', ?, ?, ?)",
                (name, hash_password(password), now, row[2]),
            )
            marked = con.execute(
                "UPDATE invites SET used = ?, used_by = ?"
                " WHERE token_hash = ? AND used IS NULL AND expires > ?",
                (now, cur.lastrowid, th, now),
            )
            if marked.rowcount != 1:
                con.rollback()
                state = self.invite_lookup(con, token)
                if state and state[0] is not None:
                    return self.send_json(410, {"error": "邀请链接已被使用"})
                return self.send_json(410, {"error": "邀请链接已过期"})
            invite_id = con.execute("SELECT id FROM invites WHERE token_hash = ?",
                                    (th,)).fetchone()[0]
            picked = [r[0] for r in con.execute(
                "SELECT edit_id FROM invite_edits WHERE invite_id = ?", (invite_id,)).fetchall()]
            if picked:
                # 勾选式邀请：这次邀请勾的剪辑落成授予，账号从此只看勾选的。
                # 新授予默认可查看（level='view'），级别由主人在成员管理里调。
                for edit_id in picked:
                    con.execute(
                        "INSERT INTO edit_grants (user_id, edit_id, level) VALUES (?, ?, 'view')",
                        (cur.lastrowid, edit_id))
                con.execute("UPDATE users SET access = 'listed' WHERE id = ?", (cur.lastrowid,))
            session_token = self.create_session(con, cur.lastrowid, now)
            con.commit()
        except sqlite3.IntegrityError:
            con.rollback()
            return self.send_json(400, {"error": "这个名字已经有人用了"})
        finally:
            con.close()
        return self.send_json(200, {"user": {"name": name, "role": "invited",
                                             "user_id": cur.lastrowid}},
                              [("Set-Cookie", self.session_cookie(session_token))])

    def manage_invitee(self, uid_raw):
        """主人给受邀者追加或收回可见剪辑：整体替换授予集合，空列表＝全部收回。"""
        try:
            target = int(str(uid_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个受邀者"})
        payload = self.read_json_body()
        edits = payload.get("edits")
        if not isinstance(edits, list):
            return self.send_json(400, {"error": "请勾选对方能看的剪辑"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT inviter_id FROM users WHERE id = ?",
                              (target,)).fetchone()
        finally:
            con.close()
        if row is None or row[0] != (self.identity or {}).get("user_id"):
            return self.send_json(404, {"error": "找不到这个受邀者"})
        if not self.check_grant_edits(edits):
            return
        selected = list(dict.fromkeys(edits))
        con = self.store.connect()
        try:
            con.execute("DELETE FROM edit_grants WHERE user_id = ?", (target,))
            for edit_id in selected:
                con.execute(
                    "INSERT INTO edit_grants (user_id, edit_id, level) VALUES (?, ?, 'view')",
                    (target, edit_id))
            # 旧式受邀者被管理一次后就转为只看勾选的。
            con.execute("UPDATE users SET access = 'listed' WHERE id = ?", (target,))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True, "edits": selected})

    def invitees_list(self):
        """主人看自己的受邀者：名字、创建时间、可见范围与各自可见的剪辑。"""
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            rows = con.execute(
                "SELECT id, name, created, access, avatar FROM users WHERE inviter_id = ?"
                " ORDER BY created",
                (uid,),
            ).fetchall()
            invitees = []
            for user_id, name, created, access, avatar in rows:
                if access == "listed":
                    edits = con.execute(
                        "SELECT edits.id, edits.title FROM edit_grants"
                        " JOIN edits ON edits.id = edit_grants.edit_id"
                        " WHERE edit_grants.user_id = ? AND edits.archived = 0"
                        " ORDER BY edits.id",
                        (user_id,),
                    ).fetchall()
                else:
                    edits = con.execute(
                        "SELECT id, title FROM edits WHERE owner_id = ? AND archived = 0"
                        " ORDER BY id",
                        (uid,),
                    ).fetchall()
                invitees.append({
                    "id": user_id, "name": name, "created": created, "access": access,
                    "avatar": avatar,
                    "edits": [{"id": e[0], "title": e[1]} for e in edits],
                })
        finally:
            con.close()
        return self.send_json(200, {"invitees": invitees})

    def invitee_remove(self, uid_raw):
        """移除本人的一位受邀者：删账号与会话，历史意见保留（作者名已冗余存储）。"""
        try:
            target = int(str(uid_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个受邀者"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT inviter_id FROM users WHERE id = ?",
                              (target,)).fetchone()
            if row is None or row[0] != (self.identity or {}).get("user_id"):
                return self.send_json(404, {"error": "找不到这个受邀者"})
            con.execute("DELETE FROM sessions WHERE user_id = ?", (target,))
            con.execute("DELETE FROM edit_grants WHERE user_id = ?", (target,))
            con.execute("DELETE FROM users WHERE id = ?", (target,))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True})

    def invite_revoke(self, token):
        """作废本人尚未使用的邀请链接：已作废的重复作废照常成功，已使用的不许作废。"""
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            row = self.invite_lookup(con, token)
            if row is None or row[2] != uid:
                return self.send_json(404, {"error": "找不到这条邀请"})
            if row[0] is not None:
                return self.send_json(400, {"error": "邀请链接已被使用"})
            if row[3] is None:
                con.execute("UPDATE invites SET revoked = ? WHERE token_hash = ?",
                            (int(time.time()), token_hash(token)))
                con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True})

    def serve_page_file(self, name):
        try:
            with open(os.path.join(PAGE_ROOT, name), "rb") as source:
                body = source.read()
        except OSError:
            return self.send_json(404, {"error": "找不到页面资源"})
        self.send_response(200)
        self.send_header("Content-Type", PAGE_TYPES[os.path.splitext(name)[1]])
        if name == "sw.js":
            # 允许 service worker 控制整站作用域（浏览器默认只允许脚本所在目录）。
            self.send_header("Service-Worker-Allowed", "/")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        page = PAGE_FILES.get(urllib.parse.urlsplit(self.path).path)
        if page is not None:
            return self.serve_page_file(page)
        if not self.gate("GET"):
            return
        segs = self.path_segments()
        if segs is not None and segs == ["api", "auth", "me"]:
            return self.auth_me()
        if segs is not None and segs[:2] == ["api", "auth", "avatar"] and len(segs) == 3:
            return self.avatar_get(segs[2])
        if segs is not None and segs == ["api", "comments", "wait"]:
            return self.comments_wait()
        if segs is not None and segs[:2] == ["api", "invites"] and len(segs) == 3:
            return self.invite_status(segs[2])
        if segs is not None and segs == ["api", "invitees"]:
            return self.invitees_list()
        if segs is not None and segs == ["api", "agents"]:
            return self.agent_list()
        if segs is not None and segs[:2] == ["api", "edits"]:
            if len(segs) == 2:
                return self.list_edits()
            if len(segs) == 3:
                edit_id = segs[2]
                if not EDIT_ID_RE.match(edit_id):
                    return self.send_json(400, {"error": "剪辑编号不合法"})
                return self.get_edit(edit_id)
            if len(segs) == 4 and segs[3] == "members":
                return self.members_list(segs[2])
            if len(segs) == 4 and segs[3] == "comments":
                return self.comment_list(segs[2])
        elif segs is not None and segs[0] == "media" and len(segs) >= 3:
            edit_id = segs[1]
            if not EDIT_ID_RE.match(edit_id):
                return self.send_json(400, {"error": "剪辑编号不合法"})
            return self.get_media(edit_id, segs[2:])
        return self.send_json(404, {"error": "找不到"})

    def do_POST(self):
        if not self.gate("POST"):
            return
        segs = self.path_segments()
        if segs is not None:
            if segs == ["api", "auth", "login"]:
                return self.auth_login()
            if segs == ["api", "auth", "logout"]:
                return self.auth_logout()
            if segs == ["api", "auth", "register"]:
                return self.auth_register()
            if segs == ["api", "auth", "password"]:
                return self.auth_password()
            if segs == ["api", "invites"]:
                return self.invite_create()
            if segs[:2] == ["api", "invites"] and len(segs) == 4 and segs[3] == "redeem":
                return self.invite_redeem(segs[2])
            if segs[:2] == ["api", "invites"] and len(segs) == 4 and segs[3] == "revoke":
                return self.invite_revoke(segs[2])
            if segs == ["api", "agents"]:
                return self.agent_create()
            if segs == ["api", "edits"]:
                return self.create_edit()
            if segs[:2] == ["api", "edits"] and len(segs) == 4 and segs[3] == "restore":
                return self.restore_edit_handler(segs[2])
            if segs[:2] == ["api", "edits"] and len(segs) == 4 and segs[3] == "submit":
                return self.submit_edit_handler(segs[2])
            if segs[:2] == ["api", "edits"] and len(segs) == 4 and segs[3] == "review":
                return self.review_edit_handler(segs[2])
            if segs[:2] == ["api", "edits"] and len(segs) in (4, 5) and segs[3] == "comments":
                if len(segs) == 4:
                    return self.comment_post(segs[2])
                if segs[4] == "send":
                    return self.comment_send_all(segs[2])
        return self.send_json(404, {"error": "找不到"})

    def do_PATCH(self):
        if not self.gate("PATCH"):
            return
        segs = self.path_segments()
        if segs is not None and segs == ["api", "auth", "me"]:
            return self.auth_rename()
        if segs is not None and segs[:2] == ["api", "invitees"] and len(segs) == 3:
            return self.manage_invitee(segs[2])
        if segs is not None and segs[:2] == ["api", "agents"] and len(segs) == 3:
            return self.agent_update(segs[2])
        if segs is not None and segs[:2] == ["api", "edits"] and len(segs) == 3:
            return self.patch_edit_handler(segs[2])
        if segs is not None and segs[:2] == ["api", "edits"] and len(segs) == 5 and segs[3] == "members":
            return self.member_set_level(segs[2], segs[4])
        if segs is not None and segs[:2] == ["api", "edits"] and len(segs) == 5 and segs[3] == "comments":
            return self.comment_patch(segs[2], segs[4])
        return self.send_json(404, {"error": "找不到"})

    def do_DELETE(self):
        if not self.gate("DELETE"):
            return
        segs = self.path_segments()
        if segs is not None and segs[:2] == ["api", "invitees"] and len(segs) == 3:
            return self.invitee_remove(segs[2])
        if segs is not None and segs[:2] == ["api", "agents"] and len(segs) == 3:
            return self.agent_delete(segs[2])
        if segs is not None and segs[:2] == ["api", "edits"] and len(segs) == 5 and segs[3] == "members":
            return self.member_remove(segs[2], segs[4])
        return self.send_json(404, {"error": "找不到"})

    def do_PUT(self):
        if not self.gate("PUT"):
            return
        segs = self.path_segments()
        if segs is not None and segs == ["api", "auth", "avatar"]:
            return self.avatar_put()
        if segs is not None and segs[:2] == ["api", "edits"] and len(segs) >= 4:
            edit_id = segs[2]
            if not EDIT_ID_RE.match(edit_id):
                return self.send_json(400, {"error": "剪辑编号不合法"})
            if segs[3] == "data" and len(segs) == 4:
                return self.put_data(edit_id)
            if segs[3] == "shots" and len(segs) == 5:
                return self.put_shot(edit_id, segs[4])
            if segs[3] == "media":
                return self.put_media(edit_id, segs[4:])
        return self.send_json(404, {"error": "找不到"})

    def list_edits(self):
        con = self.store.connect()
        try:
            sql = ("SELECT id, title, status, created, updated, pinned FROM edits"
                   " WHERE archived = 0")
            params = []
            identity = self.identity or {}
            role = identity.get("role")
            if role == "agent_member":
                # Agent 成员：只看授予它的剪辑。
                sql += " AND id IN (SELECT edit_id FROM agent_member_grants WHERE member_id = ?)"
                params.append(identity["member_id"])
            elif role == "invited" and identity.get("access") == "listed":
                # 勾选式邀请：只看授予过本人的剪辑，邀请人的新剪辑不自动扩散。
                sql += " AND id IN (SELECT edit_id FROM edit_grants WHERE user_id = ?)"
                params.append(identity["user_id"])
            else:
                owner_uid = self.attribution_uid()
                if owner_uid is None:
                    # 旧数据文件夹里连主人账号都还没有：沿用原来的全量范围。
                    if role != "agent":
                        return self.send_json(200, {"edits": []})
                else:
                    grant_uid = identity.get("user_id") if role == "invited" else owner_uid
                    sql += (" AND (owner_id = ? OR id IN"
                            " (SELECT edit_id FROM edit_grants WHERE user_id = ?))")
                    params += [owner_uid, grant_uid]
            rows = con.execute(sql + " ORDER BY pinned DESC, updated DESC, id ASC", params).fetchall()
        finally:
            con.close()
        edits = []
        for edit_id, title, status, created, updated, pinned in rows:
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
                "pinned": bool(pinned),
            })
        return self.send_json(200, {"edits": edits})

    def attribution_uid(self):
        """归属主人 uid：主人是本人，Agent 是口令的主人，受邀账号是邀请他的主人。

        Agent 口令可能建在主人都还没有的库里（旧数据文件夹）：这时先找当前原主人，
        整个库仍没有主人就返回 None，表示没有可隔离的主人。
        """
        identity = self.identity or {}
        role = identity.get("role")
        if role == "agent":
            uid = identity.get("owner_id")
            if uid is not None:
                return uid
            con = self.store.connect()
            try:
                row = con.execute(
                    "SELECT id FROM users WHERE role = 'owner' ORDER BY id LIMIT 1").fetchone()
            finally:
                con.close()
            return row[0] if row else None
        if role == "invited":
            con = self.store.connect()
            try:
                row = con.execute("SELECT inviter_id FROM users WHERE id = ?",
                                  (identity.get("user_id"),)).fetchone()
            finally:
                con.close()
            return row[0] if row else None
        return identity.get("user_id")

    def can_see_edit(self, edit_id):
        """读可见性：主人看自己的剪辑，受邀账号看邀请人的剪辑，Agent 看口令主人的剪辑；
        勾选式受邀账号（access='listed'）只看按剪辑授予的 edit_grants；
        Agent 成员只看授予它的剪辑。"""
        identity = self.identity or {}
        role = identity.get("role")
        if role == "agent_member":
            con = self.store.connect()
            try:
                return con.execute(
                    "SELECT 1 FROM agent_member_grants WHERE member_id = ? AND edit_id = ?",
                    (identity.get("member_id"), edit_id),
                ).fetchone() is not None
            finally:
                con.close()
        if role == "invited" and identity.get("access") == "listed":
            con = self.store.connect()
            try:
                return con.execute(
                    "SELECT 1 FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                    (identity.get("user_id"), edit_id),
                ).fetchone() is not None
            finally:
                con.close()
        uid = self.attribution_uid()
        if uid is None:
            return role == "agent"
        grant_uid = identity.get("user_id") if role == "invited" else uid
        con = self.store.connect()
        try:
            if con.execute("SELECT 1 FROM edits WHERE id = ? AND owner_id = ?",
                           (edit_id, uid)).fetchone():
                return True
            if grant_uid is None:
                return False
            return con.execute(
                "SELECT 1 FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                (grant_uid, edit_id),
            ).fetchone() is not None
        finally:
            con.close()

    def guard_edit(self, edit_id):
        if not self.can_see_edit(edit_id):
            self.reject(403, "没有权限查看这条剪辑")
            return False
        return True

    def guard_own_edit(self, edit_id):
        """写归属守卫：只允许主人改自己名下的剪辑（角色门已保证调用者是主人或 Agent）。"""
        uid = self.attribution_uid()
        if uid is None:
            return True
        con = self.store.connect()
        try:
            row = con.execute("SELECT owner_id FROM edits WHERE id = ?", (edit_id,)).fetchone()
        finally:
            con.close()
        if row is None or row[0] == uid:
            return True
        self.reject(403, "没有权限操作这条剪辑")
        return False

    def guard_review(self, edit_id):
        """审阅权限守卫：剪辑主人本人可审；受邀账号旧式全权可审邀请人的剪辑，
        勾选式受邀须该剪辑授予为可审阅；其余 403。Agent 已被角色门拦下。"""
        if not self.review_allowed(edit_id):
            self.reject(403, "没有权限操作这条剪辑")
            return False
        return True

    def review_allowed(self, edit_id):
        identity = self.identity or {}
        con = self.store.connect()
        try:
            row = con.execute("SELECT owner_id FROM edits WHERE id = ?", (edit_id,)).fetchone()
            if row is None:
                return False
            if row[0] is not None and row[0] == identity.get("user_id"):
                return True
            if identity.get("role") != "invited":
                return False
            if identity.get("access") == "all":
                inviter = con.execute(
                    "SELECT inviter_id FROM users WHERE id = ?",
                    (identity.get("user_id"),)).fetchone()
                return inviter is not None and row[0] == inviter[0]
            level = con.execute(
                "SELECT level FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                (identity.get("user_id"), edit_id)).fetchone()
            return level is not None and level[0] == "review"
        finally:
            con.close()

    def get_edit(self, edit_id):
        if not self.guard_edit(edit_id):
            return
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT title, status, created, updated, pinned, archived FROM edits WHERE id = ?",
                (edit_id,),
            ).fetchone()
        finally:
            con.close()
        if row is None:
            return self.send_json(404, {"error": "找不到这条剪辑"})
        return self.send_json(200, {
            "id": edit_id, "title": row[0], "status": row[1],
            "created": row[2], "updated": row[3],
            "pinned": bool(row[4]), "archived": bool(row[5]),
            "edit": self.store.read_edit_json(edit_id),
        })

    def create_edit(self):
        payload = self.read_json_body()
        title = payload.get("title")
        title = (title if isinstance(title, str) else str(title or "")).strip()
        if not title:
            return self.send_json(400, {"error": "请填剪辑名字"})
        con = self.store.connect()
        try:
            while True:
                edit_id = "edit-" + secrets.token_hex(4)
                if not con.execute("SELECT 1 FROM edits WHERE id = ?", (edit_id,)).fetchone():
                    break
            day = today()
            con.execute(
                "INSERT INTO edits (id, title, status, created, updated, pinned, archived, owner_id)"
                " VALUES (?, ?, '规划中', ?, ?, 0, 0, ?)",
                (edit_id, title, day, day, self.attribution_uid()),
            )
            con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def check_edit_id(self, edit_id):
        if not EDIT_ID_RE.match(edit_id):
            self.send_json(400, {"error": "剪辑编号不合法"})
            return False
        if not self.edit_exists(edit_id):
            self.send_json(404, {"error": "找不到这条剪辑"})
            return False
        return True

    def patch_edit_handler(self, edit_id):
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        payload = self.read_json_body()
        has_title = "title" in payload
        has_pinned = "pinned" in payload
        has_archived = "archived" in payload
        if not (has_title or has_pinned or has_archived):
            return self.send_json(400, {"error": "没有要改的内容"})
        title = None
        if has_title:
            raw = payload.get("title")
            title = (raw if isinstance(raw, str) else str(raw or "")).strip()
            if not title:
                return self.send_json(400, {"error": "请填剪辑名字"})
        for key in ("pinned", "archived"):
            if key in payload and not isinstance(payload.get(key), bool):
                return self.send_json(400, {"error": "参数不合法"})
        con = self.store.connect()
        try:
            if has_title:
                con.execute("UPDATE edits SET title = ? WHERE id = ?", (title, edit_id))
                data = self.store.read_edit_json(edit_id)
                if isinstance(data, dict):
                    data["title"] = title
                    self.store.write_edit_json(edit_id, data)
            if has_pinned:
                con.execute("UPDATE edits SET pinned = ? WHERE id = ?",
                            (1 if payload["pinned"] else 0, edit_id))
            if has_archived:
                con.execute("UPDATE edits SET archived = ? WHERE id = ?",
                            (1 if payload["archived"] else 0, edit_id))
            if has_title or has_archived:
                con.execute("UPDATE edits SET updated = ? WHERE id = ?", (today(), edit_id))
            con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def restore_edit_handler(self, edit_id):
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        con = self.store.connect()
        try:
            row = con.execute("SELECT archived FROM edits WHERE id = ?", (edit_id,)).fetchone()
            if row and row[0]:
                con.execute("UPDATE edits SET archived = 0, updated = ? WHERE id = ?",
                            (today(), edit_id))
                con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def submit_edit_handler(self, edit_id):
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        con = self.store.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            edit = self.store.read_edit_json(edit_id)
            if self.headers.get(STORYBOARD_CHECK) == "1":
                archived, = con.execute("SELECT archived FROM edits WHERE id = ?", (edit_id,)).fetchone()
                if archived:
                    return self.send_json(409, {"error": "请先找回已归档的剪辑"})
                try:
                    paths = storyboard_media(edit)
                except ValueError as exc:
                    return self.send_json(400, {"error": str(exc)})
                missing = []
                for path in paths:
                    target = self.store.safe_media_path(edit_id, path.split("/"))
                    if target is None or not os.path.isfile(target) or not os.path.getsize(target):
                        missing.append(path)
                if missing:
                    return self.send_json(400, {"error": "请先上传缺少的媒体：" + "、".join(missing)})
            elif not isinstance(edit, dict):
                return self.send_json(400, {"error": "这条剪辑还没有内容"})
            con.execute("UPDATE edits SET status = '待审阅', updated = ? WHERE id = ?",
                        (today(), edit_id))
            con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def review_edit_handler(self, edit_id):
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_review(edit_id):
            return
        payload = self.read_json_body()
        action = payload.get("action")
        if action not in ("approve", "changes"):
            return self.send_json(400, {"error": "参数不合法"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT status FROM edits WHERE id = ?", (edit_id,)).fetchone()
            if not row or row[0] != "待审阅":
                return self.send_json(400, {"error": "这条剪辑不是待审阅状态"})
            status = "已通过" if action == "approve" else "返工中"
            con.execute("UPDATE edits SET status = ?, updated = ? WHERE id = ?",
                        (status, today(), edit_id))
            con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def members_list(self, edit_id):
        """剪辑成员列表：主人（kind='owner'）与人类成员（kind='human'，level 为授予级别），按创建时间排序。"""
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        con = self.store.connect()
        try:
            row = con.execute("SELECT owner_id FROM edits WHERE id = ?", (edit_id,)).fetchone()
            entries = []
            if row is not None and row[0] is not None:
                owner = con.execute("SELECT name, created FROM users WHERE id = ?",
                                    (row[0],)).fetchone()
                if owner is not None:
                    entries.append((owner[1], {"id": row[0], "name": owner[0], "kind": "owner"}))
            grants = con.execute(
                "SELECT users.id, users.name, users.created, edit_grants.level"
                " FROM edit_grants JOIN users ON users.id = edit_grants.user_id"
                " WHERE edit_grants.edit_id = ? ORDER BY users.created",
                (edit_id,)).fetchall()
            for user_id, name, created, level in grants:
                entries.append((created, {"id": user_id, "name": name,
                                          "kind": "human", "level": level}))
        finally:
            con.close()
        entries.sort(key=lambda item: item[0])
        return self.send_json(200, {"members": [entry for _, entry in entries]})

    def member_set_level(self, edit_id, uid_raw):
        """主人改某位人类成员在该剪辑的级别：view 可查看、review 可审阅，改动立即生效。"""
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        payload = self.read_json_body()
        level = payload.get("level")
        if level not in ("view", "review"):
            return self.send_json(400, {"error": "参数不合法"})
        try:
            target = int(str(uid_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个成员"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT 1 FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                              (target, edit_id)).fetchone()
            if row is None:
                return self.send_json(404, {"error": "找不到这个成员"})
            con.execute("UPDATE edit_grants SET level = ? WHERE user_id = ? AND edit_id = ?",
                        (level, target, edit_id))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True, "level": level})

    def member_remove(self, edit_id, uid_raw):
        """主人踢出某位人类成员：删掉该剪辑的授予行，可见与权限立即收回；不能踢主人。"""
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        try:
            target = int(str(uid_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个成员"})
        con = self.store.connect()
        try:
            row = con.execute("SELECT owner_id FROM edits WHERE id = ?", (edit_id,)).fetchone()
            if row is not None and row[0] is not None and row[0] == target:
                return self.send_json(400, {"error": "不能移除主人"})
            grant = con.execute("SELECT 1 FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                                (target, edit_id)).fetchone()
            if grant is None:
                return self.send_json(404, {"error": "找不到这个成员"})
            con.execute("DELETE FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                        (target, edit_id))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True})

    def check_agent_edits(self, edits):
        """逐项检查给 Agent 勾选的剪辑：编号合法、剪辑存在、属于本人。不合格时已回错误并返回 False。"""
        uid = (self.identity or {}).get("user_id")
        for edit_id in edits:
            if not self.check_edit_id(edit_id):
                return False
            con = self.store.connect()
            try:
                row = con.execute("SELECT owner_id FROM edits WHERE id = ?",
                                  (edit_id,)).fetchone()
            finally:
                con.close()
            if row is None or row[0] != uid:
                self.send_json(400, {"error": "只能勾选自己的剪辑"})
                return False
        return True

    def agent_create(self):
        """主人添加 Agent 成员：名字＋回调地址＋勾选剪辑；口令与签名密钥自动生成，只在此返回一次。"""
        payload = self.read_json_body()
        name = str(payload.get("name") or "").strip()
        if not name:
            return self.send_json(400, {"error": "请填 Agent 名字"})
        url = payload.get("callback_url")
        url = url if isinstance(url, str) else ""
        if not (url.startswith("http://") or url.startswith("https://")) \
                or not urllib.parse.urlsplit(url).netloc:
            return self.send_json(400, {"error": "回调地址不合法"})
        edits = payload.get("edits")
        if not isinstance(edits, list) or not edits:
            return self.send_json(400, {"error": "请勾选剪辑"})
        if not self.check_agent_edits(edits):
            return
        selected = list(dict.fromkeys(edits))
        token = secrets.token_urlsafe(32)
        secret = secrets.token_hex(16)
        con = self.store.connect()
        try:
            cur = con.execute(
                "INSERT INTO agent_members (owner_id, name, token_hash, callback_url, secret,"
                " created) VALUES (?, ?, ?, ?, ?, ?)",
                ((self.identity or {}).get("user_id"), name, token_hash(token), url, secret,
                 int(time.time())),
            )
            member_id = cur.lastrowid
            for edit_id in selected:
                con.execute(
                    "INSERT INTO agent_member_grants (member_id, edit_id) VALUES (?, ?)",
                    (member_id, edit_id))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"id": member_id, "name": name, "token": token,
                                    "secret": secret, "callback_url": url, "edits": selected})

    def agent_list(self):
        """主人看自己添加的 Agent 成员：名字、回调地址、密钥、创建时间与各自勾选的剪辑。"""
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            rows = con.execute(
                "SELECT id, name, callback_url, secret, created FROM agent_members"
                " WHERE owner_id = ? ORDER BY created, id", (uid,)).fetchall()
            agents = []
            for member_id, name, url, secret, created in rows:
                edits = con.execute(
                    "SELECT edits.id, edits.title FROM agent_member_grants"
                    " JOIN edits ON edits.id = agent_member_grants.edit_id"
                    " WHERE agent_member_grants.member_id = ? ORDER BY edits.id",
                    (member_id,)).fetchall()
                agents.append({
                    "id": member_id, "name": name, "callback_url": url, "secret": secret,
                    "created": created,
                    "edits": [{"id": e[0], "title": e[1]} for e in edits],
                })
        finally:
            con.close()
        return self.send_json(200, {"agents": agents})

    def agent_update(self, member_raw):
        """主人整体替换某个 Agent 成员勾选的剪辑，改动立即生效。
        空列表＝把这个 Agent 从所有剪辑上移除（成员本身保留，任务 439 的剪辑侧移除用）。"""
        try:
            member_id = int(str(member_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个 Agent"})
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            row = con.execute("SELECT owner_id FROM agent_members WHERE id = ?",
                              (member_id,)).fetchone()
        finally:
            con.close()
        if row is None or row[0] != uid:
            return self.send_json(404, {"error": "找不到这个 Agent"})
        payload = self.read_json_body()
        edits = payload.get("edits")
        if not isinstance(edits, list):
            return self.send_json(400, {"error": "请勾选剪辑"})
        if not self.check_agent_edits(edits):
            return
        selected = list(dict.fromkeys(edits))
        con = self.store.connect()
        try:
            con.execute("DELETE FROM agent_member_grants WHERE member_id = ?", (member_id,))
            for edit_id in selected:
                con.execute(
                    "INSERT INTO agent_member_grants (member_id, edit_id) VALUES (?, ?)",
                    (member_id, edit_id))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True, "edits": selected})

    def agent_delete(self, member_raw):
        """主人踢出某个 Agent 成员：授予、待投回调与成员一起删，口令立即失效。"""
        try:
            member_id = int(str(member_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这个 Agent"})
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            row = con.execute("SELECT owner_id FROM agent_members WHERE id = ?",
                              (member_id,)).fetchone()
            if row is None or row[0] != uid:
                return self.send_json(404, {"error": "找不到这个 Agent"})
            con.execute("DELETE FROM agent_member_grants WHERE member_id = ?", (member_id,))
            con.execute("DELETE FROM callback_queue WHERE member_id = ?", (member_id,))
            con.execute("DELETE FROM agent_members WHERE id = ?", (member_id,))
            con.commit()
        finally:
            con.close()
        return self.send_json(200, {"ok": True})

    def put_shot(self, edit_id, shot_seg):
        if not self.check_edit_id(edit_id):
            return
        if not self.guard_own_edit(edit_id):
            return
        if not re.fullmatch(r"[0-9]+", shot_seg):
            return self.send_json(400, {"error": "镜头编号不合法"})
        try:
            n = int(shot_seg)
        except ValueError:
            return self.send_json(400, {"error": "镜头编号不合法"})
        payload = self.read_json_body()
        s, e = payload.get("s"), payload.get("e")
        expected = None
        header = self.headers.get("X-SBW-Expected-Shot")
        if header is not None:
            try:
                expected = json.loads(urllib.parse.unquote(header))
            except (ValueError, RecursionError):
                return self.send_json(400, {"error": "镜头版本参数不合法"})
            if (not isinstance(expected, list) or len(expected) != 3
                    or type(expected[0]) is not int or expected[0] < 1
                    or not all(finite_num(v) for v in expected[1:])):
                return self.send_json(400, {"error": "镜头版本参数不合法"})
        elif self.identity["role"] == "agent":
            return self.send_json(400, {"error": "请先读取剪辑并提供原镜头编号和起止秒数"})

        con = self.store.connect()
        try:
            # Full storyboard uploads and title changes also hold SQLite's write lock.
            con.execute("BEGIN IMMEDIATE")
            data = self.store.read_edit_json(edit_id)
            shots = data.get("shots") if isinstance(data, dict) else None
            shot = shots[n] if isinstance(shots, list) and n < len(shots) else None
            if expected is not None and (
                not isinstance(shot, dict) or type(shot.get("id")) is not int
                or not all(finite_num(shot.get(key)) for key in ("s", "e"))
                or expected != [shot["id"], shot["s"], shot["e"]]
            ):
                return self.send_json(409, {"error": "镜头已变化，请重新读取剪辑后再修改"})
            if not isinstance(shot, dict):
                return self.send_json(404, {"error": "找不到这个镜头"})
            D = data.get("D")
            if not finite_num(D):
                return self.send_json(400, {"error": "这条剪辑还没有视频长度"})
            if not finite_num(s) or not finite_num(e):
                return self.send_json(400, {"error": "参数不合法"})
            if s < 0:
                return self.send_json(400, {"error": "起点不能小于 0"})
            if s >= e:
                return self.send_json(400, {"error": "起点必须早于终点"})
            if e > D:
                return self.send_json(400, {"error": "终点超出视频长度"})
            for j, other in enumerate(shots):
                if j == n or not isinstance(other, dict):
                    continue
                other_s, other_e = other.get("s"), other.get("e")
                if finite_num(other_s) and finite_num(other_e) and s < other_e and other_s < e:
                    return self.send_json(400, {"error": "与镜头 %d 重叠" % j})
            con.execute("UPDATE edits SET updated = ? WHERE id = ?", (today(), edit_id))
            shot.update(s=s, e=e)
            self.store.write_edit_json(edit_id, data)
            con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def edit_exists(self, edit_id):
        con = self.store.connect()
        try:
            return con.execute("SELECT 1 FROM edits WHERE id = ?", (edit_id,)).fetchone() is not None
        finally:
            con.close()

    def can_write_comment(self, edit_id):
        """意见写权限：主人与 Agent 不变；受邀账号旧式全权可写，
        勾选式受邀须该剪辑授予为可审阅（可查看只读）。"""
        identity = self.identity or {}
        if identity.get("role") == "agent_member":
            # 可见性已由 guard_edit 按授予保证，Agent 成员可写。
            return True
        if identity.get("role") != "invited" or identity.get("access") != "listed":
            return True
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT level FROM edit_grants WHERE user_id = ? AND edit_id = ?",
                (identity.get("user_id"), edit_id)).fetchone()
        finally:
            con.close()
        return row is not None and row[0] == "review"

    def check_edit_for_comment(self, edit_id, write=False):
        if not EDIT_ID_RE.match(edit_id):
            self.send_json(400, {"error": "剪辑编号不合法"})
            return False
        if not self.edit_exists(edit_id):
            self.send_json(404, {"error": "找不到这条剪辑"})
            return False
        if not self.guard_edit(edit_id):
            return False
        if write and not self.can_write_comment(edit_id):
            self.reject(403, "这条剪辑你只能查看")
            return False
        return True

    def comment_post(self, edit_id):
        if not self.check_edit_for_comment(edit_id, write=True):
            return
        payload = self.read_json_body()
        shot = payload.get("shot")
        if isinstance(shot, bool) or not isinstance(shot, int) or shot < 0:
            return self.send_json(400, {"error": "镜头编号不合法"})
        text = payload.get("text")
        if not isinstance(text, str):
            return self.send_json(400, {"error": "请写意见内容"})
        identity = self.identity
        # Agent 成员没有账号 id，意见行用成员自己的 id 记草稿归属。
        uid = identity.get("member_id") if identity.get("role") == "agent_member" \
            else identity.get("user_id")
        now = int(time.time())
        con = self.store.connect()
        try:
            if not text.strip():
                con.execute(
                    "DELETE FROM comments WHERE user_id = ? AND edit_id = ? AND shot = ?"
                    " AND state = 'draft'",
                    (uid, edit_id, shot),
                )
                con.commit()
                return self.send_json(200, {"comment": None})
            row = con.execute(
                "SELECT id FROM comments WHERE user_id = ? AND edit_id = ? AND shot = ?"
                " AND state = 'draft'",
                (uid, edit_id, shot),
            ).fetchone()
            if row is None:
                cur = con.execute(
                    "INSERT INTO comments (edit_id, shot, text, user_id, author, state, created)"
                    " VALUES (?, ?, ?, ?, ?, 'draft', ?)",
                    (edit_id, shot, text, uid, self.identity["name"], now),
                )
                cid = cur.lastrowid
            else:
                cid = row[0]
                con.execute("UPDATE comments SET text = ? WHERE id = ?", (text, cid))
            sending = bool(payload.get("send"))
            if sending:
                con.execute(
                    "UPDATE comments SET state = 'sent', status = '待处理', sent_at = ?"
                    " WHERE id = ?",
                    (now, cid),
                )
            con.commit()
            if sending:
                # 意见落库后再入队回调：该剪辑授予的每个 Agent 成员各一条。
                sent_row = con.execute(
                    "SELECT %s FROM comments WHERE id = ?" % COMMENT_COLS, (cid,)
                ).fetchone()
                self.enqueue_callbacks(con, edit_id, [sent_row])
            out = con.execute(
                "SELECT %s FROM comments WHERE id = ?" % COMMENT_COLS, (cid,)
            ).fetchone()
        finally:
            con.close()
        return self.send_json(200, {"comment": comment_obj(out)})

    def comment_send_all(self, edit_id):
        if not self.check_edit_for_comment(edit_id, write=True):
            return
        identity = self.identity
        uid = identity.get("member_id") if identity.get("role") == "agent_member" \
            else identity.get("user_id")
        now = int(time.time())
        con = self.store.connect()
        try:
            ids = [r[0] for r in con.execute(
                "SELECT id FROM comments WHERE user_id = ? AND edit_id = ? AND state = 'draft'"
                " ORDER BY id",
                (uid, edit_id),
            ).fetchall()]
            rows = []
            if ids:
                con.execute(
                    "UPDATE comments SET state = 'sent', status = '待处理', sent_at = ?"
                    " WHERE id IN (%s)" % ",".join("?" * len(ids)),
                    [now] + ids,
                )
                con.commit()
                rows = con.execute(
                    "SELECT %s FROM comments WHERE id IN (%s) ORDER BY id"
                    % (COMMENT_COLS, ",".join("?" * len(ids))),
                    ids,
                ).fetchall()
                # 意见落库后再入队回调：该剪辑授予的每个 Agent 成员各一条。
                self.enqueue_callbacks(con, edit_id, rows)
        finally:
            con.close()
        return self.send_json(200, {"sent": len(ids), "comments": [comment_obj(r) for r in rows]})

    def comment_list(self, edit_id):
        if not self.guard_edit(edit_id):
            return
        if not self.check_edit_for_comment(edit_id):
            return
        uid = (self.identity or {}).get("user_id")
        con = self.store.connect()
        try:
            rows = con.execute(
                "SELECT %s FROM comments WHERE edit_id = ?"
                " AND (state = 'sent' OR (state = 'draft' AND user_id = ?))"
                " ORDER BY id" % COMMENT_COLS,
                (edit_id, uid),
            ).fetchall()
        finally:
            con.close()
        return self.send_json(200, {"comments": [comment_obj(r) for r in rows]})

    def comment_patch(self, edit_id, cid_raw):
        if not self.check_edit_for_comment(edit_id):
            return
        payload = self.read_json_body()
        status = payload.get("status")
        if status not in COMMENT_STATUSES:
            return self.send_json(400, {"error": "状态不合法"})
        try:
            cid = int(str(cid_raw))
        except ValueError:
            return self.send_json(404, {"error": "找不到这条意见"})
        question = None
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT state FROM comments WHERE id = ? AND edit_id = ?", (cid, edit_id)
            ).fetchone()
            if row is None:
                return self.send_json(404, {"error": "找不到这条意见"})
            if row[0] == "draft":
                return self.send_json(400, {"error": "草稿不能标状态"})
            if status == "需要你回答":
                q = payload.get("question")
                if isinstance(q, str):
                    question = q.strip() or None
            con.execute("UPDATE comments SET status = ?, question = ? WHERE id = ?",
                        (status, question, cid))
            con.commit()
            out = con.execute(
                "SELECT %s FROM comments WHERE id = ?" % COMMENT_COLS, (cid,)
            ).fetchone()
        finally:
            con.close()
        return self.send_json(200, {"comment": comment_obj(out)})

    def enqueue_callbacks(self, con, edit_id, comment_rows):
        """把新发送的意见入队回调：该剪辑授予的每个 Agent 成员各一条，载荷只含这条意见。"""
        if not comment_rows:
            return
        members = [r[0] for r in con.execute(
            "SELECT member_id FROM agent_member_grants WHERE edit_id = ?", (edit_id,)
        ).fetchall()]
        if not members:
            return
        title_row = con.execute("SELECT title FROM edits WHERE id = ?", (edit_id,)).fetchone()
        title = title_row[0] if title_row else edit_id
        now = int(time.time())
        for row in comment_rows:
            payload = json.dumps({
                "edit_id": edit_id, "title": title, "shot": row[2], "author": row[4],
                "text": row[3], "comment_id": row[0], "sent_at": row[9],
            }, ensure_ascii=False)
            for member_id in members:
                con.execute(
                    "INSERT OR IGNORE INTO callback_queue"
                    " (member_id, comment_id, payload, created, next_attempt)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (member_id, row[0], payload, now, now))
        con.commit()

    def comments_wait(self):
        auth = self.headers.get("Authorization") or ""
        th = token_hash(auth[7:].strip())
        uid = self.attribution_uid()
        scope = ""
        scope_params = []
        if uid is not None:
            scope = (" AND c.edit_id IN (SELECT id FROM edits WHERE owner_id = ? OR id IN"
                     " (SELECT edit_id FROM edit_grants WHERE user_id = ?))")
            scope_params = [uid, uid]
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        try:
            timeout = int(query.get("timeout", [""])[0])
        except ValueError:
            timeout = 25
        timeout = min(60, max(1, timeout))
        deadline = time.monotonic() + timeout
        con = self.store.connect()
        try:
            row = con.execute(
                "SELECT last_id FROM comment_cursors WHERE token_hash = ?", (th,)
            ).fetchone()
            cursor = row[0] if row else 0
            while True:
                rows = con.execute(
                    "SELECT c.id, c.edit_id, COALESCE(e.title, c.edit_id), c.shot,"
                    " c.author, c.text, c.sent_at"
                    " FROM comments c LEFT JOIN edits e ON e.id = c.edit_id"
                    " WHERE c.state = 'sent' AND c.id > ?" + scope + " ORDER BY c.id",
                    [cursor] + scope_params,
                ).fetchall()
                if rows:
                    new_cursor = rows[-1][0]
                    con.execute(
                        "INSERT INTO comment_cursors (token_hash, last_id, updated)"
                        " VALUES (?, ?, ?)"
                        " ON CONFLICT(token_hash) DO UPDATE SET"
                        " last_id = excluded.last_id, updated = excluded.updated",
                        (th, new_cursor, int(time.time())),
                    )
                    con.commit()
                    comments = [
                        {"id": r[0], "edit_id": r[1], "title": r[2], "shot": r[3],
                         "author": r[4], "text": r[5], "sent_at": r[6]}
                        for r in rows
                    ]
                    return self.send_json(200, {"comments": comments, "cursor": new_cursor})
                if time.monotonic() >= deadline:
                    return self.send_json(200, {"comments": [], "cursor": cursor})
                time.sleep(0.5)
        finally:
            con.close()

    def put_data(self, edit_id):
        if not self.guard_own_edit(edit_id):
            return
        raw = self.read_body()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.send_json(400, {"error": "请求体不是合法的 JSON"})
        if not isinstance(payload, dict):
            return self.send_json(400, {"error": "请求体不是合法的 JSON"})
        edit = payload.get("edit")
        if self.headers.get(STORYBOARD_CHECK) == "1":
            if payload.keys() != {"edit"}:
                return self.send_json(400, {"error": "只接受分镜资料"})
            try:
                storyboard_media(edit)
            except ValueError as exc:
                return self.send_json(400, {"error": str(exc)})
            try:
                json.dumps(edit, allow_nan=False)
            except (ValueError, RecursionError):
                return self.send_json(400, {"error": "分镜资料必须是有效的 JSON"})
            return self.save_storyboard_draft(edit_id, edit)
        title = payload.get("title")
        if not title and isinstance(edit, dict):
            title = edit.get("title")
        title = str(title or "").strip()
        if not title:
            return self.send_json(400, {"error": "缺少标题"})
        con = self.store.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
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
                "INSERT INTO edits (id, title, status, created, updated, owner_id)"
                " VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(id) DO UPDATE SET title = excluded.title,"
                " status = excluded.status, created = excluded.created, updated = excluded.updated",
                (edit_id, title, status, created, updated, self.attribution_uid()),
            )
            if edit is not None:
                self.store.write_edit_json(edit_id, edit)
            con.commit()
        finally:
            con.close()
        return self.get_edit(edit_id)

    def save_storyboard_draft(self, edit_id, edit):
        con = self.store.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            record = con.execute("SELECT title, archived, status FROM edits WHERE id = ?", (edit_id,)).fetchone()
            if record is None:
                return self.send_json(404, {"error": "请先新建剪辑"})
            title, archived, status = record
            if archived:
                return self.send_json(409, {"error": "请先找回已归档的剪辑"})
            if status not in ("规划中", "返工中"):
                return self.send_json(409, {"error": "只有规划中或返工中的剪辑可以重新填写整份分镜"})
            if edit["title"] != title:
                return self.send_json(400, {"error": "分镜标题应与剪辑名字一致"})
            con.execute("UPDATE edits SET updated = ? WHERE id = ?", (today(), edit_id))
            self.store.write_edit_json(edit_id, edit)
            con.commit()
        finally:
            con.close()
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
        if not self.guard_own_edit(edit_id):
            return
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
        if not self.guard_edit(edit_id):
            return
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


def post_callback(url, body, signature, member_id):
    """发一条回调 POST，2xx 算送达。用 http.client 而不是 urllib.request：
    后者会把 header 名 title() 化，收端按原样大小写匹配 X-SBW-* 头。"""
    parts = urllib.parse.urlsplit(url)
    selector = parts.path or "/"
    if parts.query:
        selector += "?" + parts.query
    conn = (http.client.HTTPSConnection if parts.scheme == "https"
            else http.client.HTTPConnection)(parts.netloc, timeout=5)
    try:
        conn.request("POST", selector, body=body, headers={
            "Content-Type": "application/json",
            "X-SBW-Signature": signature,
            "X-SBW-Member-Id": str(member_id),
        })
        resp = conn.getresponse()
        resp.read()
        return 200 <= resp.status < 300
    except Exception:
        return False
    finally:
        conn.close()


def callback_dispatcher(store):
    """投递队列里的回调：每 0.3 秒取一批到期条目，逐个成员独立投递。
    送达即标记；失败按 2 的幂退避（上限 60 秒）重试直到送达，
    一个成员失败不影响其他，也不重复推送。"""
    while True:
        time.sleep(0.3)
        now = int(time.time())
        con = store.connect()
        try:
            rows = con.execute(
                "SELECT id, member_id, payload, attempts FROM callback_queue"
                " WHERE delivered IS NULL AND next_attempt <= ? ORDER BY id LIMIT 50",
                (now,)).fetchall()
        finally:
            con.close()
        for queue_id, member_id, payload, attempts in rows:
            con = store.connect()
            try:
                member = con.execute(
                    "SELECT callback_url, secret FROM agent_members WHERE id = ?",
                    (member_id,)).fetchone()
            finally:
                con.close()
            if member is None or not member[0] or not member[1]:
                # 成员已被删除：这条回调不再有意义，标记后丢弃。
                con = store.connect()
                try:
                    con.execute("UPDATE callback_queue SET delivered = ? WHERE id = ?",
                                (int(time.time()), queue_id))
                    con.commit()
                finally:
                    con.close()
                continue
            url, secret = member
            body = payload.encode("utf-8")
            signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
            delivered = post_callback(url, body, signature, member_id)
            stamp = int(time.time())
            con = store.connect()
            try:
                if delivered:
                    con.execute("UPDATE callback_queue SET delivered = ? WHERE id = ?",
                                (stamp, queue_id))
                else:
                    con.execute(
                        "UPDATE callback_queue SET attempts = attempts + 1, next_attempt = ?"
                        " WHERE id = ?",
                        (stamp + min(60, 2 ** attempts), queue_id))
                con.commit()
            finally:
                con.close()


def read_password_line():
    raw = sys.stdin.buffer.readline()
    if raw.endswith(b"\n"):
        raw = raw[:-1]
    if raw.endswith(b"\r"):
        raw = raw[:-1]
    return raw.decode("utf-8", "replace")


def cmd_create_owner(store, name):
    name = (name or "").strip()
    if not name:
        print("错误：请用 --name 指定主人名字", file=sys.stderr)
        sys.exit(1)
    password = read_password_line()
    if len(password) < 8:
        print("错误：密码至少 8 位", file=sys.stderr)
        sys.exit(1)
    con = store.connect()
    try:
        if con.execute("SELECT 1 FROM users WHERE role = 'owner'").fetchone():
            print("错误：主人账号已存在", file=sys.stderr)
            sys.exit(1)
        try:
            con.execute(
                "INSERT INTO users (name, role, pw_hash, created) VALUES (?, 'owner', ?, ?)",
                (name, hash_password(password), int(time.time())),
            )
            con.commit()
        except sqlite3.IntegrityError:
            print("错误：这个名字已经有人用了", file=sys.stderr)
            sys.exit(1)
    finally:
        con.close()
    print("主人账号已创建：%s" % name)


def cmd_create_agent_token(store, name):
    name = (name or "").strip()
    if not name:
        print("错误：请用 --name 指定口令名字", file=sys.stderr)
        sys.exit(1)
    token = secrets.token_urlsafe(32)
    con = store.connect()
    try:
        con.execute(
            "INSERT INTO agent_tokens (name, token_hash, created) VALUES (?, ?, ?)",
            (name, token_hash(token), int(time.time())),
        )
        con.commit()
    finally:
        con.close()
    print(token)


def main():
    ap = argparse.ArgumentParser(description="分镜工作台后台")
    ap.add_argument("--data", help="数据文件夹（缺省读环境变量 SBW_DATA_DIR）")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("command", nargs="?", default="serve",
                    choices=("serve", "create-owner", "create-agent-token"))
    ap.add_argument("--name", help="create-owner 的主人名字，create-agent-token 的口令名字")
    args = ap.parse_args()
    data_dir = args.data or os.environ.get("SBW_DATA_DIR")
    if not data_dir:
        print("错误：未指定数据文件夹，请用 --data 指定，或设置环境变量 SBW_DATA_DIR", file=sys.stderr)
        sys.exit(2)
    store = Store(data_dir)
    Handler.store = store
    if args.command == "create-owner":
        return cmd_create_owner(store, args.name)
    if args.command == "create-agent-token":
        return cmd_create_agent_token(store, args.name)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    threading.Thread(target=callback_dispatcher, args=(store,), daemon=True).start()
    print("后台已启动 http://%s:%d 数据文件夹 %s" % (args.host, args.port, store.data_dir))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
