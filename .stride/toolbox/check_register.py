"""Open registration and default-deny checks on a throwaway data folder.

Usage: python .stride/toolbox/check_register.py <register|deny>
Needs only the server (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, get_json, with_server
from check_auth import (COOKIE, INVITED_NAME, INVITED_PW, OWNER_NAME, OWNER_PW,
                        db_one, err, expect, jbody, login, owner_cmd, redeem,
                        req, set_cookie, use)

REG_NAME = "新注册"
REG_PW = "register-pass-123"
DENY_MSG = "没有权限查看这条剪辑"


def register(srv, name, password):
    return req("POST", srv.url + "/api/auth/register",
               {"name": name, "password": password})


def cookie_of(headers):
    return set_cookie(headers).split(";")[0].strip()


def check_register(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])

    # registration is public: no invite, no sign-in first
    st, h, b = register(srv, REG_NAME, REG_PW)
    expect(st == 200, "register failed: %s %s" % (st, err(b)))
    u = (jbody(b) or {}).get("user", {})
    expect(u.get("name") == REG_NAME and u.get("role") == "invited",
           "register returned wrong user: %r" % u)
    sc = set_cookie(h)
    expect(COOKIE + "=" in sc and "HttpOnly" in sc and "Max-Age=2592000" in sc,
           "register did not sign in with a 30-day session cookie: " + sc)
    reg_cookie = cookie_of(h)
    row = db_one(data, "SELECT access, origin FROM users WHERE name = ?", (REG_NAME,))
    expect(row == ("listed", "register"), "registered row is not listed/register: %r" % (row,))

    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(reg_cookie))
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("access") == "listed",
           "me does not report listed access for the registered user")

    st, h, b = login(srv, REG_NAME, REG_PW)
    expect(st == 200, "login with the registered credentials failed")
    st, h, b = login(srv, REG_NAME, "wrong-pass-999")
    expect(st == 401 and "名字或密码不对" in err(b), "wrong password for registered user not rejected")

    # validation, same wording as invite redeem
    st, h, b = register(srv, REG_NAME, "another-pass-123")
    expect(st == 400 and "这个名字已经有人用了" in err(b), "duplicate name not rejected")
    st, h, b = register(srv, OWNER_NAME, REG_PW)
    expect(st == 400 and "这个名字已经有人用了" in err(b), "owner name reuse not rejected")
    st, h, b = register(srv, "短密码", "abc1234")
    expect(st == 400 and "密码至少 8 位" in err(b), "short password not rejected")
    st, h, b = register(srv, "   ", REG_PW)
    expect(st == 400, "blank name not rejected")
    st, h, b = register(srv, "无密码", "")
    expect(st == 400, "empty password not rejected")
    st, h, b = req("POST", srv.url + "/api/auth/register", raw=b"not json",
                   headers={"Content-Type": "application/json"})
    expect(st == 400, "malformed body not rejected with 400")

    # owner and existing invited accounts keep full access
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    owner_cookie = cookie_of(h)
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(owner_cookie))
    expect((jbody(b) or {}).get("user", {}).get("access") == "all", "owner access is not all")

    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create an invite")
    token = (jbody(b) or {}).get("token")
    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200, "invite redeem broke")
    inv_cookie = cookie_of(h)
    row = db_one(data, "SELECT access, origin FROM users WHERE name = ?", (INVITED_NAME,))
    expect(row == ("all", "invite"), "invited row is not all/invite: %r" % (row,))
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(inv_cookie))
    expect((jbody(b) or {}).get("user", {}).get("access") == "all", "invited access is not all")

    st, h, b = req("GET", srv.url + "/api/auth/me", headers=auth(srv))
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("access") == "all",
           "agent me does not report all access")


def check_deny(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    owner_cookie = cookie_of(h)

    ids = []
    for name in ("测试剪辑一", "测试剪辑二"):
        st, h, b = req("POST", srv.url + "/api/edits", {"title": name}, headers=use(owner_cookie))
        expect(st == 200, "owner create edit failed: " + err(b))
        ids.append((jbody(b) or {}).get("id"))
    expect(all(ids), "create did not return edit ids")

    st, h, b = register(srv, REG_NAME, REG_PW)
    expect(st == 200, "register failed")
    reg_cookie = cookie_of(h)

    # list is empty for the registered account
    st, body = get_json(srv.url + "/api/edits", use(reg_cookie))
    expect(st == 200 and body.get("edits") == [], "registered list is not empty: %r" % body)

    # every direct read is refused with the fixed Chinese reason
    for edit_id in ids:
        st, h, b = req("GET", srv.url + "/api/edits/" + edit_id, headers=use(reg_cookie))
        expect(st == 403 and DENY_MSG in err(b), "edit read not refused: %s %s" % (st, err(b)))
        st, h, b = req("GET", srv.url + "/media/%s/video.mp4" % edit_id, headers=use(reg_cookie))
        expect(st == 403 and DENY_MSG in err(b), "media not refused: %s %s" % (st, err(b)))
        st, h, b = req("GET", srv.url + "/media/%s/frames/0001.jpg" % edit_id, headers=use(reg_cookie))
        expect(st == 403 and DENY_MSG in err(b), "frame not refused: %s %s" % (st, err(b)))
        st, h, b = req("GET", srv.url + "/api/edits/%s/comments" % edit_id, headers=use(reg_cookie))
        expect(st == 403 and DENY_MSG in err(b), "comments read not refused: %s %s" % (st, err(b)))
        st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % edit_id,
                       {"shot": 1, "text": "想写意见"}, headers=use(reg_cookie))
        expect(st == 403 and DENY_MSG in err(b), "comment write not refused: %s %s" % (st, err(b)))
        st, h, b = req("POST", srv.url + "/api/edits/%s/comments/send" % edit_id, {},
                       headers=use(reg_cookie))
        expect(st == 403 and DENY_MSG in err(b), "comment send not refused: %s %s" % (st, err(b)))

    # owner still sees everything
    st, body = get_json(srv.url + "/api/edits", use(owner_cookie))
    expect(st == 200 and {e["id"] for e in body.get("edits", [])} == set(ids),
           "owner list lost edits")
    for edit_id in ids:
        st, body = get_json(srv.url + "/api/edits/" + edit_id, use(owner_cookie))
        expect(st == 200, "owner single read broke")

    # existing invited account still sees everything
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    token = (jbody(b) or {}).get("token")
    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200, "redeem failed")
    inv_cookie = cookie_of(h)
    st, body = get_json(srv.url + "/api/edits", use(inv_cookie))
    expect(st == 200 and {e["id"] for e in body.get("edits", [])} == set(ids),
           "invited list lost edits")
    st, body = get_json(srv.url + "/api/edits/" + ids[0], use(inv_cookie))
    expect(st == 200, "invited single read broke")

    # agent token still sees everything
    st, body = get_json(srv.url + "/api/edits", auth(srv))
    expect(st == 200 and {e["id"] for e in body.get("edits", [])} == set(ids),
           "agent list lost edits")
    st, body = get_json(srv.url + "/api/edits/" + ids[0], auth(srv))
    expect(st == 200, "agent single read broke")

    # anonymous is still 401, not 403
    st, h, b = req("GET", srv.url + "/api/edits/" + ids[0])
    expect(st == 401, "anonymous read is not 401: %s" % st)

    # refusals wrote nothing: no comment row from the registered user
    row = db_one(data, "SELECT COUNT(*) FROM comments")
    expect(row == (0,), "a refused comment write left a row: %r" % (row,))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "register":
        with_server(check_register)
    elif mode == "deny":
        with_server(check_deny)
    else:
        fail("usage: check_register.py <register|deny>")
    print("OK:", mode)


if __name__ == "__main__":
    main()