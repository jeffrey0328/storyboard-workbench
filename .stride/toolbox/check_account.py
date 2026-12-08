"""Self-service name and password change checks on a throwaway data folder.

Usage: python .stride/toolbox/check_account.py <name|password>
Needs only the server (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, with_server
from check_auth import (INVITED_NAME, INVITED_PW, OWNER_NAME, OWNER_PW,
                        db_exec, db_one, err, expect, jbody, login, owner_cmd,
                        redeem, req, set_cookie, use)

NEW_NAME = "阿青二号"
NEW_PW = "new-pass-12345"


def cookie_of(headers):
    return set_cookie(headers).split(";")[0].strip()


def invited_setup(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    owner_cookie = cookie_of(h)
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    token = (jbody(b) or {}).get("token")
    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200, "redeem failed")
    return owner_cookie, cookie_of(h)


def check_name(srv, data):
    owner_cookie, inv_cookie = invited_setup(srv, data)

    # an edit and a comment by the invited user
    st, h, b = req("POST", srv.url + "/api/edits", {"title": "改名测试片"}, headers=use(owner_cookie))
    expect(st == 200, "create edit failed")
    edit_id = (jbody(b) or {}).get("id")
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % edit_id,
                   {"shot": 1, "text": "一条意见"}, headers=use(inv_cookie))
    expect(st == 200, "comment post failed: " + err(b))
    uid = db_one(data, "SELECT id FROM users WHERE name = ?", (INVITED_NAME,))[0]

    # a grant row, if the grants table already exists (task 402 adds it), must survive renames
    has_grants = db_one(data, "SELECT name FROM sqlite_master WHERE type='table' AND name='edit_grants'")
    if has_grants:
        db_exec(data, "INSERT OR IGNORE INTO edit_grants (user_id, edit_id) VALUES (?, ?)", (uid, edit_id))

    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": "  " + NEW_NAME + "  "}, headers=use(inv_cookie))
    expect(st == 200, "rename failed: %s %s" % (st, err(b)))
    expect((jbody(b) or {}).get("user", {}).get("name") == NEW_NAME, "rename did not strip and return the new name")
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(inv_cookie))
    expect((jbody(b) or {}).get("user", {}).get("name") == NEW_NAME, "me still reports the old name")
    row = db_one(data, "SELECT author FROM comments WHERE user_id = ?", (uid,))
    expect(row == (NEW_NAME,), "comment author did not follow the rename: %r" % (row,))
    if has_grants:
        row = db_one(data, "SELECT edit_id FROM edit_grants WHERE user_id = ?", (uid,))
        expect(row == (edit_id,), "grant row did not survive the rename")

    # duplicate and blank names refused; own name allowed
    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": OWNER_NAME}, headers=use(inv_cookie))
    expect(st == 400 and "这个名字已经有人用了" in err(b), "duplicate name not rejected")
    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": "   "}, headers=use(inv_cookie))
    expect(st == 400, "blank name not rejected")
    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": NEW_NAME}, headers=use(inv_cookie))
    expect(st == 200, "renaming to the own name was refused")

    # owner can rename too; agent and anonymous cannot
    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": "主人新名"}, headers=use(owner_cookie))
    expect(st == 200, "owner rename failed")
    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": "代理改名"}, headers=auth(srv))
    expect(st == 403, "agent rename is not 403: %s" % st)
    st, h, b = req("PATCH", srv.url + "/api/auth/me", {"name": "匿名改名"})
    expect(st == 401, "anonymous rename is not 401: %s" % st)


def check_password(srv, data):
    owner_cookie, inv_cookie = invited_setup(srv, data)
    # a second session on another device
    st, h, b = login(srv, INVITED_NAME, INVITED_PW)
    expect(st == 200, "second login failed")
    other_cookie = cookie_of(h)

    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": "wrong-old-999", "new_password": NEW_PW}, headers=use(inv_cookie))
    expect(st == 400 and "旧密码不对" in err(b), "wrong old password not rejected")
    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": INVITED_PW, "new_password": "abc"}, headers=use(inv_cookie))
    expect(st == 400 and "密码至少 8 位" in err(b), "short new password not rejected")
    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": INVITED_PW}, headers=use(inv_cookie))
    expect(st == 400, "missing new password not rejected")

    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": INVITED_PW, "new_password": NEW_PW}, headers=use(inv_cookie))
    expect(st == 200, "password change failed: %s %s" % (st, err(b)))

    # current session stays, the other device is signed out
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(inv_cookie))
    expect(st == 200, "current session died after password change")
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(other_cookie))
    expect(st == 401, "other-device session survived the password change: %s" % st)

    st, h, b = login(srv, INVITED_NAME, INVITED_PW)
    expect(st == 401, "old password still signs in")
    st, h, b = login(srv, INVITED_NAME, NEW_PW)
    expect(st == 200, "new password does not sign in")

    # owner can change too; agent and anonymous cannot
    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": OWNER_PW, "new_password": "owner-new-123"}, headers=use(owner_cookie))
    expect(st == 200, "owner password change failed")
    st, h, b = login(srv, OWNER_NAME, "owner-new-123")
    expect(st == 200, "owner cannot sign in with the new password")
    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": "x", "new_password": "yyyyyyyy"}, headers=auth(srv))
    expect(st == 403, "agent password change is not 403: %s" % st)
    st, h, b = req("POST", srv.url + "/api/auth/password",
                   {"old_password": "x", "new_password": "yyyyyyyy"})
    expect(st == 401, "anonymous password change is not 401: %s" % st)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "name":
        with_server(check_name)
    elif mode == "password":
        with_server(check_password)
    else:
        fail("usage: check_account.py <name|password>")
    print("OK:", mode)


if __name__ == "__main__":
    main()