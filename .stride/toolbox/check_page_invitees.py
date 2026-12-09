"""Invitee management + invitation selection page checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_page_invitees.py <desktop|phone>
Needs only the server + Playwright Edge (no sample footage, no node).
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


def run(srv, data, width, tag):
    mobile = tag == "phone"
    P = "m-" if mobile else ""
    owner_cmd(data)
    st, body, hd = api(srv, "/api/auth/login", {"name": OWNER_NAME, "password": OWNER_PW})
    cookie = hd.get("Set-Cookie", "").split(";")[0]
    _, e1, _ = api(srv, "/api/edits", {"title": "勾选片一"}, cookie)
    _, e2, _ = api(srv, "/api/edits", {"title": "勾选片二"}, cookie)
    id1, id2 = e1["id"], e2["id"]

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel="msedge")
        ctx = browser.new_context(viewport={"width": width, "height": 844})
        ctx.add_cookies([{"name": "sbw_session", "value": cookie.split("=", 1)[1], "url": srv.url}])
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(900)

        # invitation picker: select only e1
        pg.click("#" + P + "avatar")
        pg.wait_for_timeout(200)
        pg.click("#" + P + "mk-invite")
        pg.wait_for_timeout(300)
        pg.check('#pick-list input[data-edit="' + id1 + '"]')
        pg.click("#pick-go")
        pg.wait_for_timeout(400)
        token = pg.evaluate("document.getElementById('invite').dataset.token || null")
        if not token:
            raise SystemExit("could not read invite token from UI")
        st, rb, _ = api(srv, "/api/invites/" + token + "/redeem", {"name": "受邀甲", "password": "invited-pass-123"})
        check(st == 200, tag + ": redeem selected invite")
        # invited sees only e1
        stl, hl, bl = api(srv, "/api/auth/login", {"name": "受邀甲", "password": "invited-pass-123"})
        inv_cookie = bl.get("Set-Cookie", "").split(";")[0]
        _, lst, _ = api(srv, "/api/edits", None, inv_cookie)
        check({e["id"] for e in lst["edits"]} == {id1}, tag + ": invitee sees only the picked edit")

        # settings invitee list + detail grant/revoke
        pg.click("#" + P + "avatar")
        pg.wait_for_timeout(200)
        pg.click("#" + P + "mn-settings")
        pg.wait_for_timeout(400)
        check(pg.locator('[data-act="toggle"]').count() >= 1, tag + ": invitee row with 权限管理")
        pg.click('[data-act="toggle"]')
        pg.wait_for_timeout(300)
        check(pg.locator('input[data-edit="' + id1 + '"]').is_checked(), tag + ": detail shows e1 checked")
        check(not pg.locator('input[data-edit="' + id2 + '"]').is_checked(), tag + ": detail shows e2 unchecked")
        pg.check('input[data-edit="' + id2 + '"]')
        pg.wait_for_timeout(500)
        _, lst2, _ = api(srv, "/api/edits", None, inv_cookie)
        check({e["id"] for e in lst2["edits"]} == {id1, id2}, tag + ": granting e2 takes effect")
        pg.uncheck('input[data-edit="' + id1 + '"]')
        pg.wait_for_timeout(500)
        _, lst3, _ = api(srv, "/api/edits", None, inv_cookie)
        check({e["id"] for e in lst3["edits"]} == {id2}, tag + ": revoking e1 takes effect")

        # remove invitee with confirm
        pg.click('[data-act="remove"]')
        pg.wait_for_timeout(300)
        pg.click("#cf-ok")
        pg.wait_for_timeout(500)
        check(pg.locator('[data-act="toggle"]').count() == 0, tag + ": invitee removed from list")
        stm, _, _ = api(srv, "/api/auth/me", None, inv_cookie)
        check(stm == 401, tag + ": removed invitee session dead")
        check(not errs, tag + ": no page errors %s" % errs)
        ctx.close()
        browser.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "desktop":
        with_server(lambda s, d: run(s, d, 1280, "desktop"))
    elif mode == "phone":
        with_server(lambda s, d: run(s, d, 390, "phone"))
    else:
        print("FAIL usage: check_page_invitees.py <desktop|phone>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()