"""Member levels and edit-side member management checks on a throwaway data folder.

Usage: python .stride/toolbox/check_levels.py <levels|members>
Needs only the server (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, get_json, with_server
from check_auth import (OWNER_NAME, OWNER_PW, db_one, expect, jbody,
                        login, owner_cmd, redeem, req, set_cookie, use)

VIEW_ONLY_MSG = "这条剪辑你只能查看"
OPERATE_MSG = "没有权限操作这条剪辑"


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


def fill_data(srv, headers, edit_id):
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % edit_id,
                   {"edit": {"title": "片子", "D": 5.0, "shots": []}}, headers=headers)
    expect(st == 200, "fill data failed: %s %s" % (st, emsg(b)))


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


def uid_of(data, name):
    return db_one(data, "SELECT id FROM users WHERE name = ?", (name,))[0]


def set_level(srv, owner_cookie, edit_id, uid, level):
    return req("PATCH", srv.url + "/api/edits/%s/members/%d" % (edit_id, uid),
               {"level": level}, headers=use(owner_cookie))


def check_levels(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "两级权限片")
    fill_data(srv, use(owner_cookie), ea)

    # selected invite defaults to view: read yes, comment no
    token = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token, "受邀甲", "invited-pass-123")
    expect(st == 200, "redeem failed")
    jia = cookie_of(h)
    st, body = get_json(srv.url + "/api/edits/" + ea, use(jia))
    expect(st == 200, "view-level member cannot read the edit")
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "想写意见"}, headers=use(jia))
    expect(st == 403 and VIEW_ONLY_MSG in emsg(b), "view-level comment not refused: %s %s" % (st, emsg(b)))
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments/send" % ea, {}, headers=use(jia))
    expect(st == 403 and VIEW_ONLY_MSG in emsg(b), "view-level send not refused")

    # promote to review: comment works
    uid_jia = uid_of(data, "受邀甲")
    st, h, b = set_level(srv, owner_cookie, ea, uid_jia, "review")
    expect(st == 200, "set level failed: %s %s" % (st, emsg(b)))
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "可审阅的意见", "send": True}, headers=use(jia))
    expect(st == 200, "review-level comment refused: %s %s" % (st, emsg(b)))

    # review-level member can approve / ask for changes
    st, h, b = req("POST", srv.url + "/api/edits/%s/submit" % ea, {}, headers=use(owner_cookie))
    expect(st == 200, "owner submit failed")
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % ea, {"action": "approve"}, headers=use(jia))
    expect(st == 200 and (jbody(b) or {}).get("status") == "已通过",
           "review-level approve failed: %s %s" % (st, emsg(b)))

    # a view-level member cannot review
    token2 = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token2, "受邀乙", "invited-pass-123")
    yi = cookie_of(h)
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % ea, {"action": "approve"}, headers=use(yi))
    expect(st == 403 and OPERATE_MSG in emsg(b), "view-level review not refused: %s %s" % (st, emsg(b)))
    st, body = get_json(srv.url + "/api/edits/" + ea, use(yi))
    expect(st == 200, "view-level member lost read access")

    # legacy invited (no selection) keeps comment and review abilities
    token3 = make_invite(srv, owner_cookie)
    st, h, b = redeem(srv, token3, "受邀丙", "invited-pass-123")
    bing = cookie_of(h)
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "旧式受邀意见"}, headers=use(bing))
    expect(st == 200, "legacy invited comment refused: %s %s" % (st, emsg(b)))
    st, h, b = req("POST", srv.url + "/api/edits/%s/submit" % ea, {}, headers=use(owner_cookie))
    expect(st == 200, "owner resubmit failed")
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % ea, {"action": "changes"}, headers=use(bing))
    expect(st == 200 and (jbody(b) or {}).get("status") == "返工中",
           "legacy invited ask-for-changes failed: %s %s" % (st, emsg(b)))

    # agent still cannot review; owner unchanged
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % ea, {"action": "approve"}, headers=auth(srv))
    expect(st == 403, "agent review is not 403")
    st, h, b = req("POST", srv.url + "/api/edits/%s/submit" % ea, {}, headers=use(owner_cookie))
    expect(st == 200, "owner submit broke")
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % ea, {"action": "approve"}, headers=use(owner_cookie))
    expect(st == 200, "owner review broke")


def check_members(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "成员管理片")
    token = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token, "受邀甲", "invited-pass-123")
    jia = cookie_of(h)
    token2 = make_invite(srv, owner_cookie, {"edits": [ea]})
    st, h, b = redeem(srv, token2, "受邀乙", "invited-pass-123")
    yi = cookie_of(h)
    uid_jia = uid_of(data, "受邀甲")
    uid_yi = uid_of(data, "受邀乙")
    uid_owner = uid_of(data, OWNER_NAME)
    set_level(srv, owner_cookie, ea, uid_yi, "review")

    # list members: owner + two humans with levels
    st, body = get_json(srv.url + "/api/edits/%s/members" % ea, use(owner_cookie))
    expect(st == 200, "members list failed: %s" % st)
    members = {m["name"]: m for m in body.get("members", [])}
    expect(set(members) == {OWNER_NAME, "受邀甲", "受邀乙"}, "member list wrong: %r" % list(members))
    expect(members[OWNER_NAME].get("kind") == "owner", "owner kind missing")
    expect(members["受邀甲"].get("level") == "view" and members["受邀乙"].get("level") == "review",
           "member levels wrong")
    expect(all(m.get("id") for m in members.values()), "member ids missing")

    # change level takes effect at once
    st, h, b = set_level(srv, owner_cookie, ea, uid_jia, "review")
    expect(st == 200, "level change failed")
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "升级后的意见"}, headers=use(jia))
    expect(st == 200, "promoted member still cannot comment")
    st, h, b = set_level(srv, owner_cookie, ea, uid_jia, "bogus")
    expect(st == 400 and "参数不合法" in emsg(b), "invalid level not refused")

    # kick: grant gone, read refused, list updated
    st, h, b = req("DELETE", srv.url + "/api/edits/%s/members/%d" % (ea, uid_jia), headers=use(owner_cookie))
    expect(st == 200, "kick failed: %s %s" % (st, emsg(b)))
    st, body = get_json(srv.url + "/api/edits", use(jia))
    expect(st == 200 and body.get("edits") == [], "kicked member still lists the edit")
    st, h, b = req("GET", srv.url + "/api/edits/" + ea, headers=use(jia))
    expect(st == 403, "kicked member still reads the edit")
    st, body = get_json(srv.url + "/api/edits/%s/members" % ea, use(owner_cookie))
    expect("受邀甲" not in {m["name"] for m in body.get("members", [])}, "kicked member still listed")

    # owner cannot be kicked; unknown member 404
    st, h, b = req("DELETE", srv.url + "/api/edits/%s/members/%d" % (ea, uid_owner), headers=use(owner_cookie))
    expect(st == 400 and "不能移除主人" in emsg(b), "owner kick not refused")
    st, h, b = req("DELETE", srv.url + "/api/edits/%s/members/999999" % ea, headers=use(owner_cookie))
    expect(st == 404 and "找不到这个成员" in emsg(b), "unknown member kick not 404")
    st, h, b = set_level(srv, owner_cookie, ea, 999999, "review")
    expect(st == 404, "unknown member level change not 404")

    # another owner cannot manage my members
    st, h, b = req("POST", srv.url + "/api/auth/register",
                   {"name": "另一位主人", "password": "register-pass-123"})
    other = cookie_of(h)
    st, h, b = req("GET", srv.url + "/api/edits/%s/members" % ea, headers=use(other))
    expect(st == 403 and OPERATE_MSG in emsg(b), "foreign owner members list not refused")
    st, h, b = set_level(srv, other, ea, uid_yi, "view")
    expect(st == 403, "foreign owner level change not refused")
    st, h, b = req("DELETE", srv.url + "/api/edits/%s/members/%d" % (ea, uid_yi), headers=use(other))
    expect(st == 403, "foreign owner kick not refused")

    # invited / agent / anonymous blocked by the role gate
    st, h, b = req("GET", srv.url + "/api/edits/%s/members" % ea, headers=use(yi))
    expect(st == 403, "invited members list is not 403")
    st, h, b = req("GET", srv.url + "/api/edits/%s/members" % ea, headers=auth(srv))
    expect(st == 403, "agent members list is not 403")
    st, h, b = req("GET", srv.url + "/api/edits/%s/members" % ea)
    expect(st == 401, "anonymous members list is not 401")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "levels":
        with_server(check_levels)
    elif mode == "members":
        with_server(check_members)
    else:
        fail("usage: check_levels.py <levels|members>")
    print("OK:", mode)


if __name__ == "__main__":
    main()