"""Comment checks: drafts, send, agent wake and handling states on a throwaway data folder.

Usage: python .stride/toolbox/check_comments.py <deliver|status>
Needs only the server; edits are created through the API, no sample footage or node.
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import ROOT, auth, fail, with_server
from check_auth import (INVITED_NAME, INVITED_PW, OWNER_NAME, OWNER_PW,
                        expect, jbody, login, owner_cmd, redeem, req,
                        set_cookie, use)

EDIT_ID = "comment-edit"
EDIT_TITLE = "意见样片"


def make_edit(srv, cookie, edit_id=EDIT_ID, title=EDIT_TITLE):
    st, h, b = req("PUT", srv.url + "/api/edits/%s/data" % edit_id,
                   {"title": title, "edit": {"title": title, "D": 12.0, "shots": []}},
                   headers=use(cookie))
    expect(st == 200, "could not create the edit for comments")


def accounts(srv, data):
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
    return owner_cookie, invited_cookie


def post_comment(srv, headers, shot, text, send=False, edit_id=EDIT_ID):
    payload = {"shot": shot, "text": text}
    if send:
        payload["send"] = True
    return req("POST", srv.url + "/api/edits/%s/comments" % edit_id, payload, headers=headers)


def send_drafts(srv, headers, edit_id=EDIT_ID):
    return req("POST", srv.url + "/api/edits/%s/comments/send" % edit_id, {}, headers=headers)


def get_comments(srv, headers, edit_id=EDIT_ID):
    st, h, b = req("GET", srv.url + "/api/edits/%s/comments" % edit_id, headers=headers)
    return st, jbody(b)


def patch_comment(srv, headers, cid, payload, edit_id=EDIT_ID):
    return req("PATCH", srv.url + "/api/edits/%s/comments/%s" % (edit_id, cid),
               payload, headers=headers)


def comment_of(body):
    return (body or {}).get("comment") or {}


def start_wait(srv, extra=(), token=None):
    env = dict(os.environ)
    env["SBW_TOKEN"] = srv.token if token is None else token
    return subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "tools", "sbw.py"),
         "--server", srv.url, "wait", *extra],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def still_waiting(proc, seconds, why):
    time.sleep(seconds)
    if proc.poll() is not None:
        out, errb = proc.communicate()
        fail("%s; wait exited early (code %d): %s %s" % (
            why, proc.returncode,
            out.decode("utf-8", "replace")[-300:], errb.decode("utf-8", "replace")[-300:]))


def collect(proc, timeout=10):
    try:
        out, errb = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        fail("wait did not exit within %d s after a comment was sent" % timeout)
    return (proc.returncode, out.decode("utf-8", "replace"),
            errb.decode("utf-8", "replace"))


def check_deliver(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    make_edit(srv, owner_cookie)

    st, h, b = post_comment(srv, None, 0, "匿名意见")
    expect(st == 401, "anonymous comment was not 401")
    st, h, b = post_comment(srv, auth(srv), 0, "Agent 写的意见")
    expect(st == 403, "agent could write a comment")
    st, h, b = send_drafts(srv, auth(srv))
    expect(st == 403, "agent could send drafts")
    st, h, b = req("GET", srv.url + "/api/comments/wait?timeout=1")
    expect(st == 401, "anonymous wait was not 401")
    st, h, b = req("GET", srv.url + "/api/comments/wait?timeout=1", headers=use(owner_cookie))
    expect(st == 403, "owner could use the agent wait endpoint")
    wb = start_wait(srv, token="wrong-agent-token")
    rc, out, errb = collect(wb, timeout=20)
    expect(rc != 0 and "401" in errb, "wrong-token wait was not rejected with 401")

    waits = []
    try:
        w = start_wait(srv)
        waits.append(w)
        still_waiting(w, 1.0, "wait must block when nothing was sent")

        st, h, b = post_comment(srv, use(invited_cookie), 2, "第二个镜头口型对不上")
        expect(st == 200, "invited user could not save a draft")
        expect(comment_of(jbody(b)).get("state") == "draft", "a saved note is not a draft")
        st, body = get_comments(srv, use(invited_cookie))
        expect(st == 200 and any(c.get("text") == "第二个镜头口型对不上" and c.get("state") == "draft"
                                 for c in body.get("comments", [])),
               "writer cannot see own draft")
        st, body = get_comments(srv, use(owner_cookie))
        expect(st == 200 and body.get("comments") == [], "someone else's draft leaked to the owner")
        st, body = get_comments(srv, auth(srv))
        expect(st == 200 and body.get("comments") == [], "draft leaked to the agent")
        still_waiting(w, 1.5, "a draft must not wake the agent")

        st, h, b = post_comment(srv, use(invited_cookie), 5, "这里加一个转场")
        expect(st == 200, "second draft failed")
        st, h, b = post_comment(srv, use(invited_cookie), 2, "第二个镜头口型对不上，重录")
        expect(st == 200, "rewriting a draft failed")
        st, body = get_comments(srv, use(invited_cookie))
        drafts = [c for c in body.get("comments", []) if c.get("state") == "draft"]
        expect(len(drafts) == 2, "rewriting the same shot must keep one draft, got %d" % len(drafts))

        st, h, b = send_drafts(srv, use(invited_cookie))
        expect(st == 200 and (jbody(b) or {}).get("sent") == 2,
               "send did not report 2 sent drafts")
        rc, out, errb = collect(w)
        expect(rc == 0, "wait exited nonzero: " + errb[-300:])
        for piece in (EDIT_TITLE, EDIT_ID, INVITED_NAME, "镜头 2", "镜头 5",
                      "第二个镜头口型对不上，重录", "这里加一个转场"):
            expect(piece in out, "wait output lacks %r: %s" % (piece, out))

        w2 = start_wait(srv)
        waits.append(w2)
        still_waiting(w2, 1.5, "delivered comments must not wake a new wait")

        st, h, b = post_comment(srv, use(owner_cookie), 1, "开头太慢", send=True)
        expect(st == 200 and comment_of(jbody(b)).get("state") == "sent",
               "save-and-send did not send at once")
        rc, out, errb = collect(w2)
        expect(rc == 0, "wait exited nonzero after save-and-send: " + errb[-300:])
        expect(OWNER_NAME in out and "开头太慢" in out and "镜头 1" in out,
               "save-and-send wake lacks writer/text/shot: " + out)
        expect("这里加一个转场" not in out, "an already delivered comment woke the agent again")

        st, body = get_comments(srv, auth(srv))
        sent = [c for c in body.get("comments", []) if c.get("state") == "sent"]
        expect(len(sent) == 3, "agent must see all 3 sent comments, got %d" % len(sent))
        w3 = start_wait(srv)
        waits.append(w3)
        st, h, b = patch_comment(srv, auth(srv), sent[0]["id"], {"status": "已处理"})
        expect(st == 200, "agent could not mark handled")
        still_waiting(w3, 1.5, "marking a status must not wake the agent")

        st, h, b = post_comment(srv, use(invited_cookie), 4, "结尾字幕太快", send=True)
        expect(st == 200, "backlog comment failed")
        rc, out, errb = collect(w3)
        expect(rc == 0 and "结尾字幕太快" in out,
               "a comment sent while nobody waits did not reach the next wait")
        expect("开头太慢" not in out, "backlog wake repeated an older comment")

        st, h, b = send_drafts(srv, use(invited_cookie))
        expect(st == 200 and (jbody(b) or {}).get("sent") == 0,
               "send with no drafts must report 0")

        w4 = start_wait(srv, extra=("--timeout", "2"))
        waits.append(w4)
        rc, out, errb = collect(w4, timeout=40)
        expect(rc == 0 and "没有新意见" in out,
               "wait --timeout did not report the empty result: " + out + errb[-200:])

        st, h, b = post_comment(srv, use(invited_cookie), 7, "先写一句")
        expect(st == 200, "draft for the delete test failed")
        st, h, b = post_comment(srv, use(invited_cookie), 7, "   ")
        expect(st == 200, "empty save failed")
        st, body = get_comments(srv, use(invited_cookie))
        expect(all(c.get("shot") != 7 for c in body.get("comments", [])),
               "empty save did not delete the draft")

        st, h, b = post_comment(srv, use(invited_cookie), 0, "x", edit_id="no-such-edit")
        expect(st == 404, "comment on an unknown edit was not 404")
        st, h, b = post_comment(srv, use(invited_cookie), -1, "x")
        expect(st == 400, "negative shot was accepted")
        print("PASS deliver")
    finally:
        for w in waits:
            if w.poll() is None:
                w.kill()
                w.communicate()


def check_status(srv, data):
    owner_cookie, invited_cookie = accounts(srv, data)
    make_edit(srv, owner_cookie)
    st, h, b = req("POST", srv.url + "/api/invites", {}, headers=use(owner_cookie))
    expect(st == 200, "owner could not create a second invite")
    token = (jbody(b) or {}).get("token", "")
    st, h, b = redeem(srv, token, "阿蓝", INVITED_PW)
    expect(st == 200, "second redeem failed")
    other_cookie = set_cookie(h).split(";")[0].strip()

    st, h, b = post_comment(srv, use(invited_cookie), 3, "这句台词换个说法", send=True)
    expect(st == 200, "save-and-send failed")
    cid = comment_of(jbody(b)).get("id")
    expect(isinstance(cid, int), "send did not return the comment id")

    def read_one(headers):
        st, body = get_comments(srv, headers)
        expect(st == 200, "a signed-in reader could not list comments")
        mine = [c for c in body.get("comments", []) if c.get("id") == cid]
        expect(len(mine) == 1, "sent comment missing for a reader")
        return mine[0]

    for headers in (use(owner_cookie), use(invited_cookie), use(other_cookie), auth(srv)):
        c = read_one(headers)
        expect(c.get("author") == INVITED_NAME and c.get("text") == "这句台词换个说法"
               and c.get("state") == "sent" and c.get("status") == "待处理",
               "sent comment lacks writer/text/initial status: %r" % c)

    st, h, b = post_comment(srv, use(invited_cookie), 4, "还是草稿")
    draft_id = comment_of(jbody(b)).get("id")
    st, h, b = patch_comment(srv, auth(srv), draft_id, {"status": "已处理"})
    expect(st == 400, "marking a draft was accepted")

    st, h, b = patch_comment(srv, auth(srv), cid, {"status": "已处理"})
    expect(st == 200, "agent could not mark handled")
    expect(read_one(use(other_cookie)).get("status") == "已处理",
           "handled state not visible to another reader")

    st, h, b = patch_comment(srv, auth(srv), cid,
                             {"status": "需要你回答", "question": "这里要保留原声吗？"})
    expect(st == 200, "agent could not mark needs-answer")
    c = read_one(use(invited_cookie))
    expect(c.get("status") == "需要你回答" and c.get("question") == "这里要保留原声吗？",
           "needs-answer state or question missing: %r" % c)

    st, h, b = patch_comment(srv, auth(srv), cid, {"status": "待处理"})
    expect(st == 200, "agent could not mark waiting again")
    c = read_one(use(owner_cookie))
    expect(c.get("status") == "待处理" and not c.get("question"),
           "question not cleared when leaving needs-answer: %r" % c)

    st, h, b = patch_comment(srv, auth(srv), cid, {"status": "已处理", "question": "不该保留"})
    expect(st == 200, "handled with a stray question failed")
    expect(not read_one(auth(srv)).get("question"),
           "question kept on a non-question status")

    st, h, b = patch_comment(srv, auth(srv), cid, {"status": "随便"})
    expect(st == 400, "invalid status was accepted")
    st, h, b = patch_comment(srv, auth(srv), 999999, {"status": "已处理"})
    expect(st == 404, "unknown comment was not 404")
    for headers in (use(owner_cookie), use(invited_cookie)):
        st, h, b = patch_comment(srv, headers, cid, {"status": "已处理"})
        expect(st == 403, "a human could mark a comment")
    st, h, b = patch_comment(srv, None, cid, {"status": "已处理"})
    expect(st == 401, "anonymous mark was not 401")

    make_edit(srv, owner_cookie, edit_id="other-edit", title="另一条")
    st, body = get_comments(srv, use(invited_cookie), edit_id="other-edit")
    expect(st == 200 and body.get("comments") == [], "comments leaked across edits")
    st, h, b = patch_comment(srv, auth(srv), cid, {"status": "已处理"}, edit_id="other-edit")
    expect(st == 404, "comment id accepted under the wrong edit")
    print("PASS status")


def main():
    modes = {"deliver": check_deliver, "status": check_status}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail("usage: check_comments.py <deliver|status>")
    with_server(modes[sys.argv[1]])


if __name__ == "__main__":
    main()