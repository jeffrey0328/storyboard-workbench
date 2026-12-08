"""Owner-model registration and per-owner isolation checks on a throwaway data folder.

Usage: python .stride/toolbox/check_register.py <register|isolation>
Needs only the server (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, get_json, with_server
from check_auth import (INVITED_NAME, INVITED_PW, OWNER_NAME, OWNER_PW,
                        db_one, err, expect, jbody, login, owner_cmd, redeem,
                        req, set_cookie, use)

REG_NAME = "新主人"
REG_PW = "register-pass-123"
OTHER_NAME = "另一位主人"
VIEW_MSG = "没有权限查看这条剪辑"
OPERATE_MSG = "没有权限操作这条剪辑"


def register(srv, name, password):
    return req("POST", srv.url + "/api/auth/register",
               {"name": name, "password": password})


def cookie_of(headers):
    return set_cookie(headers).split(";")[0].strip()


def create_edit(srv, headers, title):
    st, h, b = req("POST", srv.url + "/api/edits", {"title": title}, headers=headers)
    expect(st == 200, "create edit failed: %s %s" % (st, err(b)))
    eid = (jbody(b) or {}).get("id")
    expect(eid, "create did not return an edit id")
    return eid


def list_ids(srv, headers):
    st, body = get_json(srv.url + "/api/edits", headers)
    expect(st == 200, "list failed: %s" % st)
    return {e["id"] for e in body.get("edits", [])}


def check_register(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])

    # registration creates an owner, signed in at once
    st, h, b = register(srv, REG_NAME, REG_PW)
    expect(st == 200, "register failed: %s %s" % (st, err(b)))
    u = (jbody(b) or {}).get("user", {})
    expect(u.get("name") == REG_NAME and u.get("role") == "owner",
           "register did not create an owner: %r" % u)
    sc = set_cookie(h)
    expect("sbw_session=" in sc and "HttpOnly" in sc and "Max-Age=2592000" in sc,
           "register did not sign in with a 30-day session cookie: " + sc)
    reg_cookie = cookie_of(h)
    row = db_one(data, "SELECT role, origin FROM users WHERE name = ?", (REG_NAME,))
    expect(row == ("owner", "register"), "registered row is not owner/register: %r" % (row,))
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(reg_cookie))
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("role") == "owner",
           "me does not report the owner role")

    # the new owner's own space works immediately
    eid = create_edit(srv, use(reg_cookie), "新主人的片子")
    expect(eid in list_ids(srv, use(reg_cookie)), "new owner's edit missing from their own list")

    st, h, b = login(srv, REG_NAME, REG_PW)
    expect(st == 200, "login with the registered credentials failed")
    st, h, b = login(srv, REG_NAME, "wrong-pass-999")
    expect(st == 401 and "名字或密码不对" in err(b), "wrong password not rejected")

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

    # existing invited accounts keep seeing the original owner's edits
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    owner_cookie = cookie_of(h)
    owner_edit = create_edit(srv, use(owner_cookie), "原主人的片子")
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create an invite")
    token = (jbody(b) or {}).get("token")
    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("role") == "invited",
           "invite redeem broke")
    inv_cookie = cookie_of(h)
    expect(owner_edit in list_ids(srv, use(inv_cookie)),
           "existing invited account lost sight of the owner's edit")
    row = db_one(data, "SELECT inviter_id FROM users WHERE name = ?", (INVITED_NAME,))
    owner_uid = db_one(data, "SELECT id FROM users WHERE name = ?", (OWNER_NAME,))[0]
    expect(row == (owner_uid,), "invited row not bound to the inviter: %r" % (row,))

    st, h, b = req("GET", srv.url + "/api/auth/me", headers=auth(srv))
    expect(st == 200 and (jbody(b) or {}).get("user", {}).get("role") == "agent",
           "agent me broke")


def check_isolation(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    owner_cookie = cookie_of(h)
    a = create_edit(srv, use(owner_cookie), "主人的片子")

    st, h, b = register(srv, OTHER_NAME, REG_PW)
    expect(st == 200, "register failed")
    b_cookie = cookie_of(h)

    # B sees nothing of A
    expect(list_ids(srv, use(b_cookie)) == set(), "B's list is not empty before creating anything")
    st, h, b = req("GET", srv.url + "/api/edits/" + a, headers=use(b_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "B reading A not refused: %s %s" % (st, err(b)))
    for path in ("/media/%s/video.mp4" % a, "/media/%s/frames/0001.jpg" % a,
                 "/api/edits/%s/comments" % a):
        st, h, b = req("GET", srv.url + path, headers=use(b_cookie))
        expect(st == 403 and VIEW_MSG in err(b), "B GET %s not refused: %s" % (path, st))
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % a,
                   {"shot": 1, "text": "想写意见"}, headers=use(b_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "B comment write not refused")
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments/send" % a, {}, headers=use(b_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "B comment send not refused")

    # B creates their own; the two lists stay separate
    b_edit = create_edit(srv, use(b_cookie), "另一位主人的片子")
    expect(list_ids(srv, use(b_cookie)) == {b_edit}, "B's list is not exactly their own edit")
    expect(list_ids(srv, use(owner_cookie)) == {a}, "owner's list leaked B's edit")

    # owner cannot read or operate B's edit
    st, h, b = req("GET", srv.url + "/api/edits/" + b_edit, headers=use(owner_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "owner reading B not refused")
    st, h, b = req("PATCH", srv.url + "/api/edits/" + b_edit, {"title": "越界改名"},
                   headers=use(owner_cookie))
    expect(st == 403 and OPERATE_MSG in err(b), "owner PATCH B not refused: %s %s" % (st, err(b)))
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % b_edit,
                   {"edit": {"title": "越界", "D": 3.0, "shots": []}}, headers=use(owner_cookie))
    expect(st == 403 and OPERATE_MSG in err(b), "owner PUT data B not refused")
    st, h, b = req("POST", srv.url + "/api/edits/%s/restore" % b_edit, {}, headers=use(owner_cookie))
    expect(st == 403 and OPERATE_MSG in err(b), "owner restore B not refused")
    st, h, b = req("POST", srv.url + "/api/edits/%s/submit" % b_edit, {}, headers=use(owner_cookie))
    expect(st == 403 and OPERATE_MSG in err(b), "owner submit B not refused")
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % b_edit, {"action": "approve"},
                   headers=use(owner_cookie))
    expect(st == 403 and OPERATE_MSG in err(b), "owner review B not refused")

    # B manages their own edit
    st, h, b = req("PATCH", srv.url + "/api/edits/" + b_edit, {"title": "  改名成功  "},
                   headers=use(b_cookie))
    expect(st == 200 and (jbody(b) or {}).get("title") == "改名成功", "B renaming own edit failed")

    # invited sees the inviter's edits, not B's
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    token = (jbody(b) or {}).get("token")
    st, h, b = redeem(srv, token, INVITED_NAME, INVITED_PW)
    expect(st == 200, "redeem failed")
    inv_cookie = cookie_of(h)
    expect(list_ids(srv, use(inv_cookie)) == {a}, "invited list is not exactly the inviter's edits")
    st, h, b = req("GET", srv.url + "/api/edits/" + b_edit, headers=use(inv_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "invited reading B not refused")
    st, h, b = req("PATCH", srv.url + "/api/edits/" + a, {"title": "受邀越界"}, headers=use(inv_cookie))
    expect(st == 403, "invited PATCH not refused by the role gate")

    # agent acts for the original owner only
    expect(list_ids(srv, auth(srv)) == {a}, "agent list is not exactly the bound owner's edits")
    st, h, b = req("GET", srv.url + "/api/edits/" + b_edit, headers=auth(srv))
    expect(st == 403 and VIEW_MSG in err(b), "agent reading B not refused")
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % b_edit,
                   {"edit": {"title": "越界", "D": 3.0, "shots": []}}, headers=auth(srv))
    expect(st == 403 and OPERATE_MSG in err(b), "agent PUT data B not refused")
    agent_edit = create_edit(srv, auth(srv), "代理新建的片子")
    expect(agent_edit in list_ids(srv, use(owner_cookie)),
           "agent-created edit did not land in the bound owner's space")

    # anonymous still 401; refusals wrote nothing
    st, h, b = req("GET", srv.url + "/api/edits/" + a)
    expect(st == 401, "anonymous read is not 401: %s" % st)
    row = db_one(data, "SELECT COUNT(*) FROM comments")
    expect(row == (0,), "a refused comment write left a row: %r" % (row,))
    row = db_one(data, "SELECT owner_id FROM edits WHERE id = ?", (a,))
    owner_uid = db_one(data, "SELECT id FROM users WHERE name = ?", (OWNER_NAME,))[0]
    expect(row == (owner_uid,), "existing edit not bound to the original owner: %r" % (row,))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "register":
        with_server(check_register)
    elif mode == "isolation":
        with_server(check_isolation)
    else:
        fail("usage: check_register.py <register|isolation>")
    print("OK:", mode)


if __name__ == "__main__":
    main()