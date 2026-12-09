"""Auth checks: accounts, invites, sessions and the role gate on a throwaway data folder.

Usage: python .stride/toolbox/check_auth.py <invite|guard|roles>
invite/guard need only the server; roles also needs edits/ai-talk-sample and node on PATH.
"""
import json
import os
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import (ROOT, SAMPLE, SAMPLE_ID, Server, auth, fail, get,
                          local_edit, push, with_server)

OWNER_NAME = "主人"
OWNER_PW = "owner-pass-123"
INVITED_NAME = "阿青"
INVITED_PW = "invited-pass-123"
COOKIE = "sbw_session"


def req(method, url, payload=None, headers=None, raw=None):
    h = dict(headers or {})
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        h.setdefault("Content-Type", "application/json; charset=utf-8")
    elif raw is not None:
        data = raw
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def jbody(b):
    return json.loads(b.decode("utf-8")) if b else None


def err(b):
    return (jbody(b) or {}).get("error", "")


def expect(cond, msg):
    if not cond:
        fail(msg)


def set_cookie(headers):
    for k, v in headers.items():
        if k.lower() == "set-cookie":
            return v
    return ""


def use(cookie):
    return {"Cookie": cookie}


def login(srv, name, password):
    return req("POST", srv.url + "/api/auth/login", {"name": name, "password": password})


def owner_cmd(data, name=OWNER_NAME, pw=OWNER_PW):
    return subprocess.run(
        [sys.executable, os.path.join(ROOT, "server", "app.py"),
         "--data", data, "create-owner", "--name", name],
        input=(pw + "\n").encode("utf-8"), capture_output=True)


def db_exec(data, sql, params=()):
    con = sqlite3.connect(os.path.join(data, "sbw.db"))
    try:
        con.execute(sql, params)
        con.commit()
    finally:
        con.close()


def db_one(data, sql, params=()):
    con = sqlite3.connect(os.path.join(data, "sbw.db"))
    try:
        return con.execute(sql, params).fetchone()
    finally:
        con.close()


def redeem(srv, token, name, password):
    return req("POST", srv.url + "/api/invites/" + token + "/redeem",
               {"name": name, "password": password})


def check_invite(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    r2 = owner_cmd(data)
    expect(r2.returncode != 0, "a second owner account was accepted")

    st, h, b = login(srv, OWNER_NAME, "wrong-pass-999")
    expect(st == 401 and "名字或密码不对" in err(b), "wrong password not rejected with the Chinese message")
    st, h, b = login(srv, "没有这个人", OWNER_PW)
    expect(st == 401, "unknown name not rejected")
    st, h, b = login(srv, OWNER_NAME, "")
    expect(st == 400, "empty password not rejected with 400")

    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    expect((jbody(b) or {}).get("user", {}).get("role") == "owner", "login did not return the owner role")
    sc = set_cookie(h)
    expect(COOKIE + "=" in sc and "HttpOnly" in sc and "Max-Age=2592000" in sc
           and "Path=/" in sc and "SameSite=Lax" in sc,
           "session cookie missing HttpOnly/30-day flags: " + sc)
    owner_cookie = sc.split(";")[0].strip()

    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(owner_cookie))
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("name") == OWNER_NAME,
           "me did not return the owner")
    row = db_one(data, "SELECT created, expires FROM sessions")
    expect(row and abs((row[1] - row[0]) - 2592000) <= 10, "session row is not 30 days long")

    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create an invite")
    inv = jbody(b) or {}
    expect(inv.get("token") and abs(inv.get("expires_at", 0) - (time.time() + 7 * 86400)) <= 10,
           "invite expiry is not 7 days out")
    token = inv["token"]

    st, h, b = req("GET", srv.url + "/api/invites/" + token)
    expect(st == 200 and (jbody(b) or {}).get("valid") is True, "fresh invite not reported valid")

    st, h, b = redeem(srv, token, INVITED_NAME, "abc1234")
    expect(st == 400 and "密码至少 8 位" in err(b), "short password not rejected")
    st, h, b = redeem(srv, token, "   ", INVITED_PW)
    expect(st == 400, "blank name not rejected")
    st, h, b = redeem(srv, token, OWNER_NAME, INVITED_PW)
    expect(st == 400 and "这个名字已经有人用了" in err(b), "duplicate name not rejected")

    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("role") == "invited",
           "redeem did not create the invited user")
    sc = set_cookie(h)
    expect(COOKIE + "=" in sc, "redeem did not sign the invitee in")
    invited_cookie = sc.split(";")[0].strip()

    st, h, b = req("GET", srv.url + "/api/invites/" + token)
    expect(st == 410 and "已被使用" in err(b), "used invite not reported used")
    st, h, b = redeem(srv, token, "另一个人", INVITED_PW)
    expect(st == 410 and "已被使用" in err(b), "second redeem of the same link was accepted")

    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "second invite creation failed")
    token2 = (jbody(b) or {}).get("token", "")
    db_exec(data, "UPDATE invites SET expires = ? WHERE used IS NULL", (int(time.time()) - 1,))
    st, h, b = redeem(srv, token2, "过期的人", INVITED_PW)
    expect(st == 410 and "已过期" in err(b), "expired invite was accepted")
    st, h, b = req("GET", srv.url + "/api/invites/" + token2)
    expect(st == 410 and "已过期" in err(b), "expired invite not reported expired")

    st, h, b = redeem(srv, "no-such-token", "随便", INVITED_PW)
    expect(st == 404 and "不存在" in err(b), "unknown invite not 404")

    st, h, b = req("GET", srv.url + "/api/edits", headers=use(invited_cookie))
    expect(st == 200, "invited user could not read the edit list")
    st, h, b = req("GET", srv.url + "/api/edits", headers=use(owner_cookie))
    expect(st == 200, "owner cookie did not keep working without a new login")

    db_exec(data, "UPDATE sessions SET expires = ? WHERE user_id ="
                  " (SELECT id FROM users WHERE role = 'owner')", (int(time.time()) - 1,))
    st, h, b = req("GET", srv.url + "/api/edits", headers=use(owner_cookie))
    expect(st == 401, "expired session was still accepted")

    st, h, b = req("POST", srv.url + "/api/auth/logout", {}, headers=use(invited_cookie))
    expect(st == 200, "logout failed")
    expect("Max-Age=0" in set_cookie(h), "logout did not clear the cookie")
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(invited_cookie))
    expect(st == 401, "session survived logout")
    print("PASS invite")


def check_guard(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    owner_cookie = set_cookie(h).split(";")[0].strip()

    st, h, b = req("PUT", srv.url + "/api/edits/guard-edit/data",
                   {"title": "守卫样片", "edit": {"title": "守卫样片", "D": 1.0, "shots": []}},
                   headers=use(owner_cookie))
    expect(st == 200, "owner could not create the guard edit")
    st, h, b = req("PUT", srv.url + "/api/edits/guard-edit/media/final.mp4",
                   raw=b"0123456789" * 10,
                   headers={**use(owner_cookie), "Content-Type": "application/octet-stream"})
    expect(st == 200, "owner could not upload the guard video")
    st, h, b = req("PUT", srv.url + "/api/edits/guard-edit/media/frames/shot1.jpg",
                   raw=b"fakejpg",
                   headers={**use(owner_cookie), "Content-Type": "application/octet-stream"})
    expect(st == 200, "owner could not upload the guard frame")

    for path in ["/api/edits", "/api/edits/guard-edit", "/media/guard-edit/final.mp4",
                 "/media/guard-edit/frames/shot1.jpg", "/api/auth/me"]:
        st, h, b = req("GET", srv.url + path)
        expect(st == 401 and "请先登录" in err(b), "anonymous read of %s was not 401" % path)
    st, h, b = req("POST", srv.url + "/api/edits", {"title": "x"})
    expect(st == 401, "anonymous create was not 401")
    st, h, b = req("POST", srv.url + "/api/invites", {})
    expect(st == 401, "anonymous invite creation was not 401")
    st, h, b = req("GET", srv.url + "/api/edits", headers={"Authorization": "Bearer wrong-token"})
    expect(st == 401, "wrong bearer token was accepted")

    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create an invite")
    invite_token = (jbody(b) or {}).get("token", "")
    session_token = owner_cookie.split("=", 1)[1]
    blobs = b""
    for name in os.listdir(data):
        if name.startswith("sbw.db"):
            with open(os.path.join(data, name), "rb") as f:
                blobs += f.read()
    for secret in [OWNER_PW, srv.token, invite_token, session_token]:
        expect(secret.encode("utf-8") not in blobs, "a secret is stored in plaintext in the data folder")
    row = db_one(data, "SELECT pw_hash FROM users WHERE role = 'owner'")
    expect(row and row[0].startswith("scrypt$"), "owner password is not stored as an scrypt hash")
    print("PASS guard")


def check_roles(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    owner_cookie = set_cookie(h).split(";")[0].strip()
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create an invite")
    token = (jbody(b) or {}).get("token", "")
    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200, "redeem failed")
    invited_cookie = set_cookie(h).split(";")[0].strip()

    push(srv)
    st, h, b = req("GET", srv.url + "/api/edits/" + SAMPLE_ID, headers=auth(srv))
    expect(st == 200 and (jbody(b) or {}).get("edit") == local_edit(),
           "agent upload did not land intact")
    env = dict(os.environ)
    env["SBW_TOKEN"] = "wrong-agent-token"
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sbw.py"),
                        "--server", srv.url, "push", SAMPLE], cwd=ROOT, capture_output=True, env=env)
    expect(r.returncode != 0 and "401" in r.stderr.decode("utf-8", "replace"),
           "wrong agent token was not rejected by the upload tool")
    st, h, b = req("PUT", srv.url + "/api/edits/" + SAMPLE_ID + "/data", {"title": "x"},
                   headers={"Authorization": "Bearer wrong-agent-token"})
    expect(st == 401, "wrong bearer token accepted on upload")

    st, h, b = req("GET", srv.url + "/api/edits", headers=use(invited_cookie))
    expect(st == 200 and SAMPLE_ID in [e["id"] for e in (jbody(b) or {}).get("edits", [])],
           "invited user could not list edits")
    st, h, b = req("GET", srv.url + "/api/edits/" + SAMPLE_ID, headers=use(invited_cookie))
    expect(st == 200, "invited user could not read the edit")
    st, h, b = get(srv.url + "/media/" + SAMPLE_ID + "/final.mp4", use(invited_cookie))
    expect(st == 200, "invited user could not read the video")
    st, h, b = get(srv.url + "/media/" + SAMPLE_ID + "/final.mp4",
                   {**use(invited_cookie), "Range": "bytes=0-99"})
    expect(st == 206, "invited user could not range-read the video")
    st, h, b = get(srv.url + "/media/" + SAMPLE_ID + "/frames/shot1.jpg", use(invited_cookie))
    expect(st == 200, "invited user could not read the frame")

    # This check verifies the permission gate, not handler existence. Tasks
    # 386/387/390 implement create/patch/restore, shot save and review/submit,
    # so those accept the 404 stub (before) or the real handler (after); shot
    # save and review may also legitimately answer 400. 401/403 verdicts are
    # unchanged except review: task 419 opens review to review-level invited
    # members, so invited review accepts 200/400 (gate passes) as well as the
    # pre-419 403. Routes owned by later tasks keep the exact 404 stub expectation.
    future = [
        ("POST", "/api/edits", {"title": "新剪辑"}, (200, 404), (200, 404), (403,)),
        ("PATCH", "/api/edits/" + SAMPLE_ID, {"title": "改名"}, (200, 404), (403,), (403,)),
        # Agents pass the role gate, but need a current shot version to save.
        ("PUT", "/api/edits/" + SAMPLE_ID + "/shots/0", {"s": 0, "e": 1}, (200, 400, 404), (400,), (403,)),
        ("POST", "/api/edits/" + SAMPLE_ID + "/review", {"action": "approve"}, (200, 400, 404), (403,), (200, 400, 403)),
        ("POST", "/api/edits/" + SAMPLE_ID + "/restore", {}, (200, 404), (200, 404), (403,)),
        ("POST", "/api/edits/" + SAMPLE_ID + "/submit", {}, (200, 404), (200, 404), (403,)),
    ]
    for method, path, payload, want_owner, want_agent, want_invited in future:
        st, h, b = req(method, srv.url + path, payload)
        expect(st == 401, "anonymous %s %s was not 401" % (method, path))
        st, h, b = req(method, srv.url + path, payload, headers=use(invited_cookie))
        expect(st in want_invited and (st != 403 or "没有权限" in err(b)),
               "invited %s %s got %d, want one of %s" % (method, path, st, want_invited))
        st, h, b = req(method, srv.url + path, payload, headers=use(owner_cookie))
        expect(st in want_owner, "owner %s %s got %d, want one of %s (gate must pass)"
               % (method, path, st, want_owner))
        st, h, b = req(method, srv.url + path, payload, headers=auth(srv))
        expect(st in want_agent, "agent %s %s got %d, want one of %s"
               % (method, path, st, want_agent))

    st, h, b = req("POST", srv.url + "/api/invites", {})
    expect(st == 401, "anonymous invite creation was not 401")
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(invited_cookie))
    expect(st == 403, "invited user could create an invite")
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=auth(srv))
    expect(st == 403, "agent could create an invite")
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create an invite")

    st, h, b = req("PUT", srv.url + "/api/edits/role-test/data", {"title": "权限测试"},
                   headers=use(invited_cookie))
    expect(st == 403, "invited user could upload edit data")
    st, h, b = req("PUT", srv.url + "/api/edits/role-test/media/x.mp4", raw=b"123",
                   headers={**use(invited_cookie), "Content-Type": "application/octet-stream"})
    expect(st == 403, "invited user could upload media")
    st, h, b = req("PUT", srv.url + "/api/edits/role-test/data", {"title": "权限测试"},
                   headers=use(owner_cookie))
    expect(st == 200, "owner could not upload edit data")
    st, h, b = req("PUT", srv.url + "/api/edits/role-test/media/x.mp4", raw=b"123",
                   headers={**use(owner_cookie), "Content-Type": "application/octet-stream"})
    expect(st == 200, "owner could not upload media")
    st, h, b = req("PUT", srv.url + "/api/edits/role-test/data", {"title": "权限测试"},
                   headers=auth(srv))
    expect(st == 200, "agent could not upload edit data")
    print("PASS roles")


def main():
    modes = {"invite": check_invite, "guard": check_guard, "roles": check_roles}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail("usage: check_auth.py <invite|guard|roles>")
    which = sys.argv[1]
    if which == "roles" and not os.path.isdir(SAMPLE):
        fail("sample edit edits/ai-talk-sample is missing on this machine")
    with_server(modes[which])


if __name__ == "__main__":
    main()
