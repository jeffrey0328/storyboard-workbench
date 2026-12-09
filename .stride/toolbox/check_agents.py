"""Agent members and isolated wake-up callback checks on a throwaway data folder.

Usage: python .stride/toolbox/check_agents.py <member|callback>
Needs only the server (no sample footage, no node). The callback mode starts two
local receiver servers to stand in for the Agents' own endpoints.
"""
import hmac
import hashlib
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import auth, fail, free_port, get_json, with_server
from check_auth import (OWNER_NAME, OWNER_PW, db_one, expect, jbody,
                        login, owner_cmd, redeem, req, set_cookie, use)

VIEW_MSG = "没有权限查看这条剪辑"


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


def owner_login(srv, data):
    r = owner_cmd(data)
    expect(r.returncode == 0, "create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    expect(st == 200, "owner login failed")
    return cookie_of(h)


def add_agent(srv, owner_cookie, name, url, edits):
    return req("POST", srv.url + "/api/agents",
               {"name": name, "callback_url": url, "edits": edits}, headers=use(owner_cookie))


def bearer(token):
    return {"Authorization": "Bearer " + token}


RECORDS = []


def make_receiver(control):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            if control["fail"]:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(b"fail")
                return
            RECORDS.append({"path": self.path, "headers": dict(self.headers), "body": body})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *a):
            pass
    return H


def start_receiver():
    control = {"fail": False}
    port = free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_receiver(control))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, "http://127.0.0.1:%d/hook" % port, control


def check_member(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "授予的片子")
    eb = create_edit(srv, use(owner_cookie), "没授予的片子")

    st, h, b = add_agent(srv, owner_cookie, "剪辑助手", "http://127.0.0.1:9/hook", [ea])
    expect(st == 200, "add agent failed: %s %s" % (st, emsg(b)))
    agent = jbody(b) or {}
    token = agent.get("token")
    expect(token and agent.get("secret") and agent.get("id"), "add agent did not return credentials")

    # agent sees only granted edits, can comment and mark, cannot review/create/submit
    st, body = get_json(srv.url + "/api/edits", bearer(token))
    expect(st == 200 and {e["id"] for e in body.get("edits", [])} == {ea},
           "agent list is not exactly the granted edit")
    st, body = get_json(srv.url + "/api/edits/" + ea, bearer(token))
    expect(st == 200, "agent cannot read granted edit")
    st, h, b = req("GET", srv.url + "/api/edits/" + eb, headers=bearer(token))
    expect(st == 403 and VIEW_MSG in emsg(b), "agent reads ungranted edit")
    st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                   {"shot": 1, "text": "Agent 的意见", "send": True}, headers=bearer(token))
    expect(st == 200, "agent comment refused: %s %s" % (st, emsg(b)))
    cid = (jbody(b) or {}).get("comment", {}).get("id")
    st, h, b = req("PATCH", srv.url + "/api/edits/%s/comments/%s" % (ea, cid),
                   {"status": "已处理"}, headers=bearer(token))
    expect(st == 200, "agent mark handling refused: %s %s" % (st, emsg(b)))
    st, h, b = req("POST", srv.url + "/api/edits/%s/review" % ea, {"action": "approve"}, headers=bearer(token))
    expect(st == 403, "agent review is not 403")
    st, h, b = req("POST", srv.url + "/api/edits", {"title": "Agent 新建"}, headers=bearer(token))
    expect(st == 403, "agent create is not 403")
    st, h, b = req("POST", srv.url + "/api/edits/%s/submit" % ea, {}, headers=bearer(token))
    expect(st == 403, "agent submit is not 403")

    # list my agents; foreign owner cannot manage
    st, body = get_json(srv.url + "/api/agents", use(owner_cookie))
    expect(st == 200 and any(a["name"] == "剪辑助手" for a in body.get("agents", [])),
           "my agent list missing the agent")
    st, h, b = req("POST", srv.url + "/api/auth/register",
                   {"name": "另一位主人", "password": "register-pass-123"})
    other = cookie_of(h)
    st, h, b = req("DELETE", srv.url + "/api/agents/%s" % agent["id"], headers=use(other))
    expect(st == 404, "foreign owner delete agent is not 404")
    st, body = get_json(srv.url + "/api/agents", use(other))
    expect(st == 200 and body.get("agents") == [], "foreign owner sees my agents")

    # validation
    st, h, b = add_agent(srv, owner_cookie, "  ", "http://127.0.0.1:9/hook", [ea])
    expect(st == 400, "empty agent name not rejected")
    st, h, b = add_agent(srv, owner_cookie, "坏地址", "not-a-url", [ea])
    expect(st == 400, "bad callback url not rejected")
    st, h, b = add_agent(srv, owner_cookie, "空勾选", "http://127.0.0.1:9/hook", [])
    expect(st == 400, "empty edits not rejected")
    st, h, b = req("POST", srv.url + "/api/auth/register",
                   {"name": "第三位主人", "password": "register-pass-123"})
    third = cookie_of(h)
    foreign_edit = create_edit(srv, use(third), "别人的片子")
    st, h, b = add_agent(srv, owner_cookie, "勾别人", "http://127.0.0.1:9/hook", [foreign_edit])
    expect(st == 400 and "只能勾选自己的剪辑" in emsg(b), "foreign edit not rejected")

    # role gate on management
    st, h, b = req("POST", srv.url + "/api/agents",
                   {"name": "x", "callback_url": "http://127.0.0.1:9/hook", "edits": [ea]}, headers=auth(srv))
    expect(st == 403, "deployment agent add is not 403")
    st, h, b = req("GET", srv.url + "/api/agents")
    expect(st == 401, "anonymous agent list is not 401")

    # delete revokes the token
    st, h, b = req("DELETE", srv.url + "/api/agents/%s" % agent["id"], headers=use(owner_cookie))
    expect(st == 200, "delete agent failed")
    st, h, b = req("GET", srv.url + "/api/edits", headers=bearer(token))
    expect(st == 401, "deleted agent token still works")


def check_callback(srv, data):
    owner_cookie = owner_login(srv, data)
    ea = create_edit(srv, use(owner_cookie), "回调片")
    eb = create_edit(srv, use(owner_cookie), "不回调片")

    del RECORDS[:]
    srv_a, url_a, ctl_a = start_receiver()
    srv_b, url_b, ctl_b = start_receiver()
    try:
        st, h, b = add_agent(srv, owner_cookie, "助手A", url_a, [ea])
        expect(st == 200, "add agent A failed")
        a = jbody(b) or {}
        st, h, b = add_agent(srv, owner_cookie, "助手B", url_b, [ea])
        expect(st == 200, "add agent B failed")
        bb = jbody(b) or {}

        # B's endpoint is down at delivery time; A's is healthy
        ctl_b["fail"] = True
        st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % ea,
                       {"shot": 2, "text": "叫醒意见", "send": True}, headers=use(owner_cookie))
        expect(st == 200, "owner comment failed")
        time.sleep(2.0)
        a_recs = [r for r in RECORDS if r["headers"].get("X-SBW-Member-Id") == str(a["id"])]
        expect(len(a_recs) == 1, "agent A did not get exactly one callback: %d" % len(a_recs))
        rec = a_recs[0]
        payload = json.loads(rec["body"].decode("utf-8"))
        expect(payload.get("edit_id") == ea and payload.get("text") == "叫醒意见"
               and payload.get("shot") == 2, "callback payload wrong: %r" % payload)
        want_sig = hmac.new(a["secret"].encode("utf-8"), rec["body"], hashlib.sha256).hexdigest()
        expect(rec["headers"].get("X-SBW-Signature") == want_sig, "callback signature invalid")
        b_recs = [r for r in RECORDS if r["headers"].get("X-SBW-Member-Id") == str(bb["id"])]
        expect(len(b_recs) == 0, "failing agent B should not have a delivered callback yet")

        # a comment on the ungranted edit wakes nobody
        st, h, b = req("POST", srv.url + "/api/edits/%s/comments" % eb,
                       {"shot": 1, "text": "无关意见", "send": True}, headers=use(owner_cookie))
        expect(st == 200, "owner comment on eb failed")
        time.sleep(1.5)
        a_recs2 = [r for r in RECORDS if r["headers"].get("X-SBW-Member-Id") == str(a["id"])]
        expect(len(a_recs2) == 1, "ungranted edit triggered a callback")

        # B recovers; the queued callback retries until delivered, A is not duplicated
        ctl_b["fail"] = False
        deadline = time.time() + 15
        b_done = []
        while time.time() < deadline:
            b_done = [r for r in RECORDS if r["headers"].get("X-SBW-Member-Id") == str(bb["id"])]
            if b_done:
                break
            time.sleep(0.5)
        expect(len(b_done) == 1, "agent B never got the retry callback: %d" % len(b_done))
        if b_done:
            want_b = hmac.new(bb["secret"].encode("utf-8"), b_done[0]["body"], hashlib.sha256).hexdigest()
            expect(b_done[0]["headers"].get("X-SBW-Signature") == want_b, "agent B signature invalid")
            expect(json.loads(b_done[0]["body"].decode("utf-8")).get("edit_id") == ea,
                   "agent B payload scoped wrong")
        a_final = [r for r in RECORDS if r["headers"].get("X-SBW-Member-Id") == str(a["id"])]
        expect(len(a_final) == 1, "agent A got a duplicate callback: %d" % len(a_final))
    finally:
        srv_a.shutdown()
        srv_b.shutdown()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "member":
        with_server(check_member)
    elif mode == "callback":
        with_server(check_callback)
    else:
        fail("usage: check_agents.py <member|callback>")
    print("OK:", mode)


if __name__ == "__main__":
    main()