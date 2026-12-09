"""Review flow checks: submit / approve / ask-for-changes on a throwaway data folder.

Usage: python .stride/toolbox/check_review.py <flow|reject>
Needs only the server; content is uploaded through the API, no sample footage or node.
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import ROOT, auth, fail, with_server
from check_auth import err, expect, jbody, req, use
from check_comments import accounts
from check_edits import TODAY, days_ago, err_text, list_body, out_text, sbw

EDIT_ID = "review-edit"
TITLE = "审阅样片"
CONTENT = {
    "title": TITLE, "D": 12.0,
    "shots": [
        {"id": 1, "s": 0, "e": 4.0, "sub": "第一句"},
        {"id": 2, "s": 4.5, "e": 8.0, "sub": "第二句"},
    ],
    "subs": [[0.0, 2.0, "第一句"], [4.5, 6.0, "第二句"]],
}


def submit(srv, headers, edit_id=EDIT_ID):
    return req("POST", srv.url + "/api/edits/%s/submit" % edit_id, {}, headers=headers)


def review(srv, headers, action, edit_id=EDIT_ID):
    return req("POST", srv.url + "/api/edits/%s/review" % edit_id,
               {"action": action}, headers=headers)


def read_back(srv, headers, edit_id=EDIT_ID):
    st, h, b = req("GET", srv.url + "/api/edits/%s" % edit_id, headers=headers)
    expect(st == 200, "could not read back the edit")
    return jbody(b) or {}


def put_content(srv, headers, updated=None, edit_id=EDIT_ID):
    payload = {"title": TITLE, "edit": CONTENT}
    if updated:
        payload["created"] = updated
        payload["updated"] = updated
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % edit_id, payload, headers=headers)
    expect(st == 200, "could not upload content for review checks")


def expect_state(srv, headers, status, updated, why, edit_id=EDIT_ID):
    body = read_back(srv, headers, edit_id)
    expect(body.get("status") == status,
           "%s: status is %r, want %r" % (why, body.get("status"), status))
    expect(body.get("updated") == updated,
           "%s: updated is %r, want %r" % (why, body.get("updated"), updated))
    entry = next(e for e in list_body(srv, headers) if e["id"] == edit_id)
    expect(entry.get("status") == status and entry.get("updated") == updated,
           "%s: list entry does not carry the new status/date: %r" % (why, entry))
    return body


def check_flow(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    st, h, b = req("POST", srv.url + "/api/edits", {"title": TITLE}, headers=use(owner_cookie))
    expect(st == 200, "could not create the name-only edit")
    body = jbody(b) or {}
    edit_id = body.get("id")
    expect(edit_id, "create did not return an id")
    expect(body.get("status") == "规划中" and body.get("edit") is None,
           "a new edit is not 规划中 with no content: %r" % body)

    put_content(srv, auth(srv), updated=days_ago(3), edit_id=edit_id)
    body = read_back(srv, use(owner_cookie), edit_id)
    expect(body.get("status") == "规划中", "uploading content changed the status")
    expect(body.get("updated") == days_ago(3), "baseline updated date is not the old one")
    expect(body.get("edit") == CONTENT, "uploaded content did not land intact")

    r = sbw(srv, "submit", edit_id)
    expect(r.returncode == 0, "sbw submit failed: " + err_text(r)[-300:])
    expect(edit_id in out_text(r) and "待审阅" in out_text(r),
           "sbw submit did not report the edit as 待审阅: %r" % out_text(r))
    body = expect_state(srv, use(invited_cookie), "待审阅", TODAY, "agent submit", edit_id)
    expect(body.get("created") == days_ago(3), "submit changed the created date")
    expect(body.get("edit") == CONTENT, "submit changed the content")
    with open(os.path.join(data, "edits", edit_id, "edit.json"), encoding="utf-8") as f:
        expect(json.load(f) == CONTENT, "submit rewrote edit.json")

    st, h, b = review(srv, use(owner_cookie), "approve", edit_id)
    expect(st == 200, "owner approve failed: %d %s" % (st, err(b)))
    expect((jbody(b) or {}).get("status") == "已通过", "approve response is not 已通过")
    expect_state(srv, use(owner_cookie), "已通过", TODAY, "approve", edit_id)

    st, h, b = submit(srv, auth(srv), edit_id)
    expect(st == 200, "agent resubmit after approve failed: %d %s" % (st, err(b)))
    expect_state(srv, use(owner_cookie), "待审阅", TODAY, "resubmit after approve", edit_id)
    st, h, b = submit(srv, auth(srv), edit_id)
    expect(st == 200, "repeat submit while 待审阅 failed: %d %s" % (st, err(b)))
    expect_state(srv, use(owner_cookie), "待审阅", TODAY, "repeat submit", edit_id)

    put_content(srv, auth(srv), updated=days_ago(2), edit_id=edit_id)
    st, h, b = review(srv, use(owner_cookie), "changes", edit_id)
    expect(st == 200, "owner ask-for-changes failed: %d %s" % (st, err(b)))
    expect((jbody(b) or {}).get("status") == "返工中", "changes response is not 返工中")
    body = expect_state(srv, use(owner_cookie), "返工中", TODAY, "ask for changes", edit_id)
    expect(body.get("created") == days_ago(2), "review changed the created date")
    expect(body.get("edit") == CONTENT, "review changed the content")

    st, h, b = submit(srv, use(owner_cookie), edit_id)
    expect(st == 200, "owner submit was rejected: %d %s" % (st, err(b)))
    expect_state(srv, use(owner_cookie), "待审阅", TODAY, "owner submit", edit_id)
    st, h, b = review(srv, use(owner_cookie), "approve", edit_id)
    expect(st == 200, "second approve failed: %d %s" % (st, err(b)))
    expect_state(srv, use(invited_cookie), "已通过", TODAY, "full loop", edit_id)
    print("PASS flow")


def check_reject(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    put_content(srv, use(owner_cookie), updated=days_ago(4))
    before = read_back(srv, use(owner_cookie))

    def unchanged(why):
        after = read_back(srv, use(owner_cookie))
        expect(after.get("status") == before.get("status"), "%s: status changed" % why)
        expect(after.get("updated") == before.get("updated"), "%s: updated date changed" % why)
        expect(after.get("edit") == before.get("edit"), "%s: content changed" % why)

    st, h, b = submit(srv, use(invited_cookie))
    expect(st == 403 and "没有权限" in err(b), "invited submit was not 403")
    st, h, b = submit(srv, None)
    expect(st == 401, "anonymous submit was not 401")
    for action in ("approve", "changes"):
        st, h, b = review(srv, use(invited_cookie), action)
        expect(st == 400 and "不是待审阅" in err(b),
               "invited %s on a 规划中 edit was not 400: %d %s" % (action, st, err(b)))
        st, h, b = review(srv, auth(srv), action)
        expect(st == 403, "agent %s was not 403" % action)
        st, h, b = review(srv, None, action)
        expect(st == 401, "anonymous %s was not 401" % action)
    unchanged("role rejection")

    st, h, b = review(srv, use(owner_cookie), "approve")
    expect(st == 400 and "不是待审阅" in err(b),
           "approve on a 规划中 edit was not rejected: %d %s" % (st, err(b)))
    unchanged("review before submit")

    st, h, b = submit(srv, use(owner_cookie))
    expect(st == 200, "owner submit failed: %d %s" % (st, err(b)))
    for payload in ({}, {"action": "ok"}, {"action": "通过"}, {"action": True}, {"action": 1}):
        st, h, b = req("POST", srv.url + "/api/edits/%s/review" % EDIT_ID,
                       payload, headers=use(owner_cookie))
        expect(st == 400 and "参数不合法" in err(b),
               "bad review body %r was not rejected: %d %s" % (payload, st, err(b)))
        after = read_back(srv, use(owner_cookie))
        expect(after.get("status") == "待审阅", "bad review body %r changed the status" % payload)
    st, h, b = review(srv, use(owner_cookie), "approve")
    expect(st == 200, "approve failed: %d %s" % (st, err(b)))
    st, h, b = review(srv, use(owner_cookie), "approve")
    expect(st == 400 and "不是待审阅" in err(b), "second approve without resubmit was accepted")
    st, h, b = review(srv, use(owner_cookie), "changes")
    expect(st == 400 and "不是待审阅" in err(b), "changes on 已通过 was accepted")
    after = read_back(srv, use(owner_cookie))
    expect(after.get("status") == "已通过", "rejected review changed the status")

    st, h, b = req("POST", srv.url + "/api/edits", {"title": "空片"}, headers=use(owner_cookie))
    expect(st == 200, "could not create the name-only edit")
    empty_id = (jbody(b) or {}).get("id")
    st, h, b = submit(srv, use(owner_cookie), empty_id)
    expect(st == 400 and "还没有内容" in err(b),
           "submit of a content-less edit was not rejected: %d %s" % (st, err(b)))
    empty = read_back(srv, use(owner_cookie), empty_id)
    expect(empty.get("status") == "规划中" and empty.get("updated") == empty.get("created"),
           "rejected submit changed the empty edit: %r" % empty)

    st, h, b = submit(srv, use(owner_cookie), "no-such-edit")
    expect(st == 404 and "找不到这条剪辑" in err(b), "unknown edit submit was not 404")
    st, h, b = review(srv, use(owner_cookie), "approve", "no-such-edit")
    expect(st == 404 and "找不到这条剪辑" in err(b), "unknown edit review was not 404")
    st, h, b = submit(srv, use(owner_cookie), "Bad_ID")
    expect(st == 400 and "剪辑编号不合法" in err(b), "illegal edit id submit was not 400")
    st, h, b = review(srv, use(owner_cookie), "approve", "Bad_ID")
    expect(st == 400 and "剪辑编号不合法" in err(b), "illegal edit id review was not 400")

    r = sbw(srv, "submit", "no-such-edit")
    expect(r.returncode != 0 and "找不到这条剪辑" in err_text(r),
           "sbw submit of an unknown edit did not fail with the backend message: %r" % err_text(r))
    env = dict(os.environ)
    env["SBW_TOKEN"] = "wrong-agent-token"
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sbw.py"),
                        "--server", srv.url, "submit", EDIT_ID],
                       cwd=ROOT, env=env, capture_output=True)
    expect(r.returncode != 0 and "401" in r.stderr.decode("utf-8", "replace"),
           "wrong agent token was not rejected by sbw submit")
    after = read_back(srv, use(owner_cookie))
    expect(after.get("status") == "已通过", "failed command changed the status")
    with open(os.path.join(data, "edits", EDIT_ID, "edit.json"), encoding="utf-8") as f:
        expect(json.load(f) == CONTENT, "edit.json on disk was modified")
    print("PASS reject")


def main():
    modes = {"flow": check_flow, "reject": check_reject}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail("usage: check_review.py <flow|reject>")
    with_server(modes[sys.argv[1]])


if __name__ == "__main__":
    main()