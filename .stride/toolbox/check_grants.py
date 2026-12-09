"""Invitation selection and grant management checks on a throwaway data folder.

Usage: python .stride/toolbox/check_grants.py <select|manage>
Needs only the server (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, get_json, with_server
from check_auth import (OWNER_NAME, OWNER_PW, db_one, err, expect, jbody,
                        login, owner_cmd, redeem, req, set_cookie, use)

VIEW_MSG = "没有权限查看这条剪辑"


def cookie_of(headers):
    return set_cookie(headers).split(";")[0].strip()


def create_edit(srv, headers, title):
    st, h, b = req("POST", srv.url + "/api/edits", {"title": title}, headers=headers)
    expect(st == 200, "create edit failed: %s %s" % (st, err(b)))
    return (jbody(b) or {}).get("id")


def list_ids(srv, headers):
    st, body = get_json(srv.url + "/api/edits", headers)
    expect(st == 200, "list failed: %s" % st)
    return {e["id"] for e in body.get("edits", [])}


def make_invite(srv, owner_cookie, payload=None):
    st, h, b = req("POST", srv.url + "/api/invites",
                   {} if payload is None else payload, headers=use(owner_cookie))
    expect(st == 200, "invite create failed: %s %s" % (st, err(b)))
    return (jbody(b) or {}).get("token")


def owner_login(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    return cookie_of(h)


def check_select(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "勾选的片子")
    eb = create_edit(srv, use(owner_cookie), "没勾选的片子")

    # selected invite: invitee sees exactly the picked edit
    token = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token, "受邀甲", "invited-pass-123")
    expect(st == 200, "redeem failed: " + err(b))
    inv_cookie = cookie_of(h)
    expect(list_ids(srv, use(inv_cookie)) == {ea}, "selected invitee list is not exactly the picked edit")
    st, h, b = req("GET", srv.url + "/api/edits/" + eb, headers=use(inv_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "unpicked edit read not refused")
    st, h, b = req("GET", srv.url + "/media/%s/video.mp4" % eb, headers=use(inv_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "unpicked media not refused")
    st, h, b = req("GET", srv.url + "/api/edits/%s/comments" % eb, headers=use(inv_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "unpicked comments not refused")
    # selected invite defaults to view: comment refused until promoted to review
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "想写意见"}, headers=use(inv_cookie))
    expect(st == 403 and "这条剪辑你只能查看" in err(b),
           "view-level comment not refused: %s %s" % (st, err(b)))
    uid_jia = db_one(data, "SELECT id FROM users WHERE name = ?", ("受邀甲",))[0]
    st, h, b = req("PATCH", srv.url + "/api/edits/%s/members/%d" % (ea, uid_jia),
                   {"level": "review"}, headers=use(owner_cookie))
    expect(st == 200, "promote to review failed: %s %s" % (st, err(b)))
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "勾选片子的意见"}, headers=use(inv_cookie))
    expect(st == 200, "review-level comment on the picked edit refused: " + err(b))
    st, body = get_json(srv.url + "/api/edits/%s/comments" % ea, use(inv_cookie))
    expect(st == 200 and any(c.get("text") == "勾选片子的意见" for c in body.get("comments", [])),
           "picked edit comments not readable")

    # later edits do not spread to the selected invitee
    ec = create_edit(srv, use(owner_cookie), "后来新建的片子")
    expect(list_ids(srv, use(inv_cookie)) == {ea}, "later edit leaked to the selected invitee")

    # legacy invite without selection keeps the old full-inviter visibility
    token2 = make_invite(srv, owner_cookie)
    st, h, b = redeem(srv, token2, "受邀乙", "invited-pass-123")
    expect(st == 200, "legacy redeem failed")
    legacy_cookie = cookie_of(h)
    expect(list_ids(srv, use(legacy_cookie)) == {ea, eb, ec},
           "legacy invitee lost the full inviter visibility")

    # selection validation
    st, h, b = req("POST", srv.url + "/api/invites", {"edits": []}, headers=use(owner_cookie))
    expect(st == 400, "empty selection not rejected")
    st, h, b = req("POST", srv.url + "/api/invites", {"edits": ["edit-ffffffff"]},
                   headers=use(owner_cookie))
    expect(st == 400, "unknown edit in selection not rejected")
    st, h, b = req("POST", srv.url + "/api/invites", {"edits": "not-a-list"},
                   headers=use(owner_cookie))
    expect(st == 400, "non-list selection not rejected")
    # another owner's edit cannot be picked
    st, h, b = req("POST", srv.url + "/api/auth/register",
                   {"name": "另一位主人", "password": "register-pass-123"})
    expect(st == 200, "register failed")
    other_cookie = cookie_of(h)
    other_edit = create_edit(srv, use(other_cookie), "别人的片子")
    st, h, b = req("POST", srv.url + "/api/invites", {"edits": [other_edit]},
                   headers=use(owner_cookie))
    expect(st == 400 and "只能勾选自己的剪辑" in err(b), "another owner's edit not rejected")
    # invited and agent cannot create invites (role gate)
    st, h, b = req("POST", srv.url + "/api/invites", {"edits": [ea]}, headers=use(inv_cookie))
    expect(st == 403, "invited invite-create is not 403")
    st, h, b = req("POST", srv.url + "/api/invites", {"edits": [ea]}, headers=auth(srv))
    expect(st == 403, "agent invite-create is not 403")


def check_manage(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "片子一")
    eb = create_edit(srv, use(owner_cookie), "片子二")
    token = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token, "受邀甲", "invited-pass-123")
    expect(st == 200, "redeem failed")
    inv_cookie = cookie_of(h)
    uid = db_one(data, "SELECT id FROM users WHERE name = ?", ("受邀甲",))[0]

    # extend
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": [ea, eb]},
                   headers=use(owner_cookie))
    expect(st == 200, "extend failed: %s %s" % (st, err(b)))
    expect(list_ids(srv, use(inv_cookie)) == {ea, eb}, "extend did not take effect")
    # revoke all
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": []},
                   headers=use(owner_cookie))
    expect(st == 200, "revoke-all failed")
    expect(list_ids(srv, use(inv_cookie)) == set(), "revoke-all left edits visible")
    st, h, b = req("GET", srv.url + "/api/edits/" + ea, headers=use(inv_cookie))
    expect(st == 403 and VIEW_MSG in err(b), "revoked edit still readable")
    # give back one
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": [eb]},
                   headers=use(owner_cookie))
    expect(st == 200, "give-back failed")
    expect(list_ids(srv, use(inv_cookie)) == {eb}, "give-back did not take effect")

    # validation: only my edits, only my invitees
    st, h, b = req("POST", srv.url + "/api/auth/register",
                   {"name": "另一位主人", "password": "register-pass-123"})
    other_cookie = cookie_of(h)
    other_edit = create_edit(srv, use(other_cookie), "别人的片子")
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": [other_edit]},
                   headers=use(owner_cookie))
    expect(st == 400 and "只能勾选自己的剪辑" in err(b), "another owner's edit not rejected in manage")
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": ["edit-ffffffff"]},
                   headers=use(owner_cookie))
    expect(st == 400, "unknown edit not rejected in manage")
    st, h, b = req("PATCH", srv.url + "/api/invitees/999999", {"edits": [ea]},
                   headers=use(owner_cookie))
    expect(st == 404, "unknown invitee not 404")
    # the other owner cannot manage my invitee
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": []},
                   headers=use(other_cookie))
    expect(st == 404, "another owner's manage is not 404")
    # invited and agent blocked by the role gate
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": [ea]},
                   headers=use(inv_cookie))
    expect(st == 403, "invited manage is not 403")
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid, {"edits": [ea]}, headers=auth(srv))
    expect(st == 403, "agent manage is not 403")

    # legacy invitee converts to managed selection
    token2 = make_invite(srv, owner_cookie)
    st, h, b = redeem(srv, token2, "受邀乙", "invited-pass-123")
    legacy_cookie = cookie_of(h)
    uid2 = db_one(data, "SELECT id FROM users WHERE name = ?", ("受邀乙",))[0]
    expect(list_ids(srv, use(legacy_cookie)) == {ea, eb}, "legacy invitee visibility broke")
    st, h, b = req("PATCH", srv.url + "/api/invitees/%d" % uid2, {"edits": [ea]},
                   headers=use(owner_cookie))
    expect(st == 200, "legacy convert failed")
    expect(list_ids(srv, use(legacy_cookie)) == {ea}, "legacy convert did not narrow visibility")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "select":
        with_server(check_select)
    elif mode == "manage":
        with_server(check_manage)
    else:
        fail("usage: check_grants.py <select|manage>")
    print("OK:", mode)


if __name__ == "__main__":
    main()