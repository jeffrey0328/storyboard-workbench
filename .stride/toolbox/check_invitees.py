"""My-invitees list, removal and invite revocation checks on a throwaway data folder.

Usage: python .stride/toolbox/check_invitees.py <list|remove|revoke>
Needs only the server (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, get_json, with_server
from check_auth import (OWNER_NAME, OWNER_PW, db_one, expect, jbody,
                        login, owner_cmd, redeem, req, set_cookie, use)


def emsg(b):
    try:
        return (jbody(b) or {}).get("error", "")
    except Exception:
        return ""


def cookie_of(headers):
    return set_cookie(headers).split(";")[0].strip()


def create_edit(srv, headers, title):
    st, h, b = req("POST", srv.url + "/api/edits", {"title": title}, headers=headers)
    expect(st == 200, "create edit failed: %s %s" % (st, emsg(b)))
    return (jbody(b) or {}).get("id")


def make_invite(srv, owner_cookie, payload=None):
    st, h, b = req("POST", srv.url + "/api/invites",
                   {} if payload is None else payload, headers=use(owner_cookie))
    expect(st == 200, "invite create failed: %s %s" % (st, emsg(b)))
    return (jbody(b) or {}).get("token")


def owner_login(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    return cookie_of(h)


def register_other(srv):
    st, h, b = req("POST", srv.url + "/api/auth/register",
                   {"name": "另一位主人", "password": "register-pass-123"})
    expect(st == 200, "register failed")
    return cookie_of(h)


def invitees(srv, headers):
    st, body = get_json(srv.url + "/api/invitees", headers)
    expect(st == 200, "invitees list failed: %s" % st)
    return body.get("invitees", [])


def check_list(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "片子一")
    eb = create_edit(srv, use(owner_cookie), "片子二")

    token = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token, "受邀甲", "invited-pass-123")
    expect(st == 200, "redeem failed")
    token2 = make_invite(srv, owner_cookie)
    st, h, b = redeem(srv, token2, "受邀乙", "invited-pass-123")
    expect(st == 200, "legacy redeem failed")

    rows = invitees(srv, use(owner_cookie))
    by_name = {r["name"]: r for r in rows}
    expect(set(by_name) == {"受邀甲", "受邀乙"}, "invitee list is not exactly my two: %r" % list(by_name))
    expect({e["id"] for e in by_name["受邀甲"]["edits"]} == {ea},
           "selected invitee's visible edits wrong")
    expect({e["id"] for e in by_name["受邀乙"]["edits"]} == {ea, eb},
           "legacy invitee's visible edits wrong")
    expect(all(e.get("title") for r in rows for e in r["edits"]), "edit titles missing")
    expect(all(r.get("id") and r.get("created") is not None and r.get("access") for r in rows),
           "invitee entries missing id/created/access")

    # another owner's invitee never appears in my list
    other_cookie = register_other(srv)
    token3 = make_invite(srv, other_cookie)
    st, h, b = redeem(srv, token3, "别家受邀", "invited-pass-123")
    expect(st == 200, "other redeem failed")
    rows = invitees(srv, use(owner_cookie))
    expect({r["name"] for r in rows} == {"受邀甲", "受邀乙"}, "another owner's invitee leaked into my list")

    # role gate
    inv_cookie = cookie_of(h)
    st, h, b = req("GET", srv.url + "/api/invitees", headers=use(inv_cookie))
    expect(st == 403, "invited list is not 403")
    st, h, b = req("GET", srv.url + "/api/invitees", headers=auth(srv))
    expect(st == 403, "agent list is not 403")
    st, h, b = req("GET", srv.url + "/api/invitees")
    expect(st == 401, "anonymous list is not 401")


def check_remove(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "片子一")
    token = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token, "受邀甲", "invited-pass-123")
    expect(st == 200, "redeem failed")
    inv_cookie = cookie_of(h)
    uid = db_one(data, "SELECT id FROM users WHERE name = ?", ("受邀甲",))[0]
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "留下的意见", "send": True}, headers=use(inv_cookie))
    expect(st == 200, "comment post failed: " + emsg(b))

    st, h, b = req("DELETE", srv.url + "/api/invitees/%d" % uid, headers=use(owner_cookie))
    expect(st == 200, "remove failed: %s %s" % (st, emsg(b)))
    st, h, b = req("GET", srv.url + "/api/auth/me", headers=use(inv_cookie))
    expect(st == 401, "removed invitee session survived")
    st, h, b = login(srv, "受邀甲", "invited-pass-123")
    expect(st == 401, "removed invitee can still sign in")
    st, body = get_json(srv.url + "/api/edits/%s/comments" % ea, use(owner_cookie))
    expect(st == 200 and any(c.get("author") == "受邀甲" and c.get("text") == "留下的意见"
                             for c in body.get("comments", [])),
           "removed invitee's comment did not survive")
    expect(invitees(srv, use(owner_cookie)) == [], "removed invitee still listed")
    st, h, b = req("DELETE", srv.url + "/api/invitees/%d" % uid, headers=use(owner_cookie))
    expect(st == 404, "second remove is not 404")

    # another owner's invitee cannot be removed by me
    other_cookie = register_other(srv)
    token2 = make_invite(srv, other_cookie)
    st, h, b = redeem(srv, token2, "别家受邀", "invited-pass-123")
    other_uid = db_one(data, "SELECT id FROM users WHERE name = ?", ("别家受邀",))[0]
    st, h, b = req("DELETE", srv.url + "/api/invitees/%d" % other_uid, headers=use(owner_cookie))
    expect(st == 404, "another owner's invitee remove is not 404")
    st, h, b = req("DELETE", srv.url + "/api/invitees/999999", headers=use(owner_cookie))
    expect(st == 404, "unknown invitee remove is not 404")

    # role gate: reuse another owner's still-valid invitee session
    st, h, b = login(srv, "别家受邀", "invited-pass-123")
    foreign_cookie = cookie_of(h)
    st, h, b = req("DELETE", srv.url + "/api/invitees/%d" % other_uid, headers=use(foreign_cookie))
    expect(st == 403, "invited remove is not 403")
    st, h, b = req("DELETE", srv.url + "/api/invitees/%d" % other_uid, headers=auth(srv))
    expect(st == 403, "agent remove is not 403")
    st, h, b = req("DELETE", srv.url + "/api/invitees/%d" % other_uid)
    expect(st == 401, "anonymous remove is not 401")


def check_revoke(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "片子一")
    token = make_invite(srv, owner_cookie, {"edits": [ea]})

    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token, {}, headers=use(owner_cookie))
    expect(st == 200, "revoke failed: %s %s" % (st, emsg(b)))
    st, h, b = req("GET", srv.url + "/api/invites/" + token)
    expect(st == 410 and "邀请链接已失效" in emsg(b), "revoked status not 410 已失效: %s %s" % (st, emsg(b)))
    st, h, b = redeem(srv, token, "想钻空子", "invited-pass-123")
    expect(st == 410 and "邀请链接已失效" in emsg(b), "revoked redeem not refused")
    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token, {}, headers=use(owner_cookie))
    expect(st == 200, "second revoke is not idempotent 200")

    # used invites cannot be revoked
    token2 = make_invite(srv, owner_cookie)
    st, h, b = redeem(srv, token2, "受邀甲", "invited-pass-123")
    expect(st == 200, "redeem failed")
    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token2, {}, headers=use(owner_cookie))
    expect(st == 400 and "邀请链接已被使用" in emsg(b), "used invite revoke not refused")

    # unknown and foreign invites
    st, h, b = req("POST", srv.url + "/api/invites/never-existed/revoke", {}, headers=use(owner_cookie))
    expect(st == 404, "unknown invite revoke is not 404")
    other_cookie = register_other(srv)
    token3 = make_invite(srv, other_cookie)
    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token3, {}, headers=use(owner_cookie))
    expect(st == 404, "another owner's invite revoke is not 404")

    # role gate
    st, h, b = login(srv, "受邀甲", "invited-pass-123")
    inv_cookie = cookie_of(h)
    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token3, {}, headers=use(inv_cookie))
    expect(st == 403, "invited revoke is not 403")
    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token3, {}, headers=auth(srv))
    expect(st == 403, "agent revoke is not 403")
    st, h, b = req("POST", srv.url + "/api/invites/%s/revoke" % token3, {})
    expect(st == 401, "anonymous revoke is not 401")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "list":
        with_server(check_list)
    elif mode == "remove":
        with_server(check_remove)
    elif mode == "revoke":
        with_server(check_revoke)
    else:
        fail("usage: check_invitees.py <list|remove|revoke>")
    print("OK:", mode)


if __name__ == "__main__":
    main()