"""Member levels / edit-side panel / Agent member page checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_page_members.py <manage|access>
Needs the server + Playwright Edge (no sample footage, no node).
"""
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import with_server
from check_auth import owner_cmd, OWNER_NAME, OWNER_PW
from playwright.sync_api import sync_playwright

fails = []

EDITS_DATA = {
    "title": "测试片", "ratio": "16:9", "D": 10,
    "shots": [{"id": 1, "s": 0, "e": 10, "sub": "测试镜头", "form": "口播", "pip": False, "hue": 200}],
    "subs": [], "cards": [], "sfx": [], "cuts": [],
}


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def api(srv, path, payload=None, cookie=None, method=None):
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    data = json.dumps(payload).encode() if payload is not None else None
    m = method or ("POST" if data is not None else "GET")
    req = urllib.request.Request(srv.url + path, data=data, headers=headers, method=m)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode() or "null"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "null"), dict(e.headers)


def login_cookie(srv, name, pw):
    st, b, hd = api(srv, "/api/auth/login", {"name": name, "password": pw})
    return hd.get("Set-Cookie", "").split(";")[0]


def run_manage(srv, data):
    owner_cmd(data)
    oc = login_cookie(srv, OWNER_NAME, OWNER_PW)
    _, e1, _ = api(srv, "/api/edits", {"title": "成员片"}, oc)
    eid = e1["id"]
    api(srv, "/api/edits/%s/data" % eid, {"edit": EDITS_DATA}, oc, method="PUT")
    _, inv, _ = api(srv, "/api/invites", {"edits": [eid]}, oc)
    api(srv, "/api/invites/" + inv["token"] + "/redeem", {"name": "受邀甲", "password": "invited-pass-123"})
    _, il, _ = api(srv, "/api/invitees", None, oc)
    uid = il["invitees"][0]["id"]

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        ctx = b.new_context(viewport={"width": 1280, "height": 844})
        ctx.add_cookies([{"name": "sbw_session", "value": oc.split("=", 1)[1], "url": srv.url}])
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(900)
        # settings invitee detail level seg
        pg.click("#avatar"); pg.wait_for_timeout(200)
        pg.click("#mn-settings"); pg.wait_for_timeout(400)
        pg.click('[data-act="toggle"]'); pg.wait_for_timeout(300)
        pg.click('[data-level="review"]'); pg.wait_for_timeout(500)
        check(pg.locator('[data-level="review"]').first.get_attribute("aria-pressed") == "true"
              or "on" in (pg.locator('[data-level="review"]').first.get_attribute("class") or ""),
              "settings detail level change shows review selected")
        # edit-side member panel: level + kick
        pg.goto(srv.url + "/edit.html?edit=" + eid)
        pg.wait_for_timeout(1200)
        pg.click("#mem-open"); pg.wait_for_timeout(400)
        check(pg.locator("#mem-body [data-kick]").count() >= 1, "member panel lists human with kick")
        pg.click('#mem-body [data-level="view"]'); pg.wait_for_timeout(500)
        check(pg.locator('#mem-body [data-level="view"]').first.get_attribute("aria-pressed") == "true"
              or "on" in (pg.locator('#mem-body [data-level="view"]').first.get_attribute("class") or ""),
              "member panel level change shows view selected")
        pg.click("#mem-body [data-kick]"); pg.wait_for_timeout(300)
        pg.click("#cf-ok"); pg.wait_for_timeout(500)
        _, il4, _ = api(srv, "/api/invitees", None, oc)
        check(len(il4["invitees"]) == 0, "member panel kick removes invitee")
        # add Agent
        pg.goto(srv.url + "/index.html"); pg.wait_for_timeout(700)
        pg.click("#avatar"); pg.wait_for_timeout(200)
        pg.click("#mn-settings"); pg.wait_for_timeout(400)
        pg.click("#ag-add"); pg.wait_for_timeout(300)
        pg.fill("#ag-name", "剪辑助手")
        pg.fill("#ag-url", "https://agent.example.com/hook")
        pg.check('#ag-edits input[data-edit="' + eid + '"]')
        pg.click("#ag-save"); pg.wait_for_timeout(600)
        check(pg.locator("[data-agent-id]").count() >= 1, "agent row appears")
        check("agent.example.com" in pg.inner_text("#settings"), "agent callback shown")
        pg.click('[data-act="remove-agent"]'); pg.wait_for_timeout(300)
        pg.click("#cf-ok"); pg.wait_for_timeout(500)
        check(pg.locator("[data-agent-id]").count() == 0, "agent removed after confirm")
        check(not errs, "no page errors %s" % errs)
        ctx.close(); b.close()


def run_access(srv, data):
    owner_cmd(data)
    oc = login_cookie(srv, OWNER_NAME, OWNER_PW)
    _, e1, _ = api(srv, "/api/edits", {"title": "权限片"}, oc)
    eid = e1["id"]
    api(srv, "/api/edits/%s/data" % eid, {"edit": EDITS_DATA}, oc, method="PUT")
    _, invA, _ = api(srv, "/api/invites", {"edits": [eid]}, oc)
    api(srv, "/api/invites/" + invA["token"] + "/redeem", {"name": "查看甲", "password": "invited-pass-123"})
    _, invB, _ = api(srv, "/api/invites", {"edits": [eid]}, oc)
    api(srv, "/api/invites/" + invB["token"] + "/redeem", {"name": "审阅乙", "password": "invited-pass-123"})
    _, il, _ = api(srv, "/api/invitees", None, oc)
    byname = {x["name"]: x["id"] for x in il["invitees"]}
    api(srv, "/api/edits/%s/members/%d" % (eid, byname["审阅乙"]), {"level": "review"}, oc, method="PATCH")
    # owner submits so review bar has something to act on
    api(srv, "/api/edits/%s/submit" % eid, {}, oc)

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        for name, want_review in (("查看甲", False), ("审阅乙", True)):
            c = login_cookie(srv, name, "invited-pass-123")
            ctx = b.new_context(viewport={"width": 1280, "height": 844})
            ctx.add_cookies([{"name": "sbw_session", "value": c.split("=", 1)[1], "url": srv.url}])
            pg = ctx.new_page()
            pg.goto(srv.url + "/edit.html?edit=" + eid)
            pg.wait_for_timeout(1300)
            rbar = pg.locator("#rbar").is_visible()
            check(rbar == want_review, "%s review bar visible=%s (want %s)" % (name, rbar, want_review))
            # open the first shot's full-screen sheet to reach the comment input
            pg.evaluate("window.ShotSheet && window.ShotSheet.open(1)")
            pg.wait_for_timeout(600)
            comp = pg.locator("#m-full .mc-comp input")
            if want_review:
                check(comp.count() >= 1 and comp.is_enabled(), name + " can write comment")
            else:
                check(comp.count() == 0, name + " view-only has no comment input")
            ctx.close()
        b.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "manage":
        with_server(run_manage)
    elif mode == "access":
        with_server(run_access)
    else:
        print("FAIL usage: check_page_members.py <manage|access>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()