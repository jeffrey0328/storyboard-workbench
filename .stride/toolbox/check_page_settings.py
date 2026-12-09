"""Settings page + account self-service checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_page_settings.py <desktop|phone>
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


def api_login(srv, name, password):
    req = urllib.request.Request(srv.url + "/api/auth/login",
                                 data=json.dumps({"name": name, "password": password}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def run(srv, data, width, tag):
    mobile = tag == "phone"
    P = "m-" if mobile else ""
    r = owner_cmd(data)
    if r.returncode != 0:
        raise SystemExit("create-owner failed")
    # a second account to test duplicate rename
    req = urllib.request.Request(srv.url + "/api/auth/register",
                                 data=json.dumps({"name": "重名靶子", "password": "register-pass-123"}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    urllib.request.urlopen(req, timeout=10).read()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel="msedge")
        ctx = browser.new_context(viewport={"width": width, "height": 844})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(800)
        pg.fill("#" + P + "lg-user", OWNER_NAME)
        pg.fill("#" + P + "lg-pass", OWNER_PW)
        pg.click("#" + P + "login-form button[type=submit]")
        pg.wait_for_timeout(1100)
        # open settings from the avatar menu
        pg.click("#" + P + "avatar")
        pg.wait_for_timeout(200)
        pg.click("#" + P + "mn-settings")
        pg.wait_for_timeout(400)
        check(pg.locator("#" + P + "settings").is_visible(), tag + ": settings reachable from avatar menu")

        # rename: empty refused, duplicate refused, valid succeeds
        pg.fill("#" + P + "st-name", "   ")
        pg.click("#" + P + "st-name-save")
        pg.wait_for_timeout(300)
        check(pg.inner_text("#" + P + "st-name-err").strip() != "", tag + ": empty name refused")
        pg.fill("#" + P + "st-name", "重名靶子")
        pg.click("#" + P + "st-name-save")
        pg.wait_for_timeout(400)
        check("这个名字已经有人用了" in pg.inner_text("#" + P + "st-name-err"), tag + ": duplicate name Chinese error")
        pg.fill("#" + P + "st-name", "主人新名")
        pg.click("#" + P + "st-name-save")
        pg.wait_for_timeout(500)
        check(pg.inner_text("#" + P + "st-name-err").strip() == "", tag + ": valid rename no error")
        check("主人新名" in pg.inner_text("#" + P + "settings"), tag + ": settings shows new name")

        # password: wrong old refused, short new refused, valid keeps session
        pg.fill("#" + P + "st-pw-old", "wrong-old-999")
        pg.fill("#" + P + "st-pw-new", "brand-new-pass-1")
        pg.click("#" + P + "st-pw-save")
        pg.wait_for_timeout(400)
        check("旧密码不对" in pg.inner_text("#" + P + "st-pw-err"), tag + ": wrong old password Chinese error")
        pg.fill("#" + P + "st-pw-old", OWNER_PW)
        pg.fill("#" + P + "st-pw-new", "abc")
        pg.click("#" + P + "st-pw-save")
        pg.wait_for_timeout(400)
        check("密码至少 8 位" in pg.inner_text("#" + P + "st-pw-err"), tag + ": short new password Chinese error")
        pg.fill("#" + P + "st-pw-old", OWNER_PW)
        pg.fill("#" + P + "st-pw-new", "brand-new-pass-1")
        pg.click("#" + P + "st-pw-save")
        pg.wait_for_timeout(600)
        check(pg.inner_text("#" + P + "st-pw-err").strip() == "", tag + ": valid password change no error")
        pg.reload()
        pg.wait_for_timeout(900)
        check(pg.locator("#" + P + "home").is_visible() or pg.locator("#" + P + "settings").is_visible(),
              tag + ": session survives password change")
        check(not errs, tag + ": no page errors %s" % errs)
        ctx.close()
        browser.close()

    check(api_login(srv, "主人新名", "brand-new-pass-1") == 200, tag + ": relogin with new name+password works")
    check(api_login(srv, "主人新名", OWNER_PW) == 401, tag + ": old password no longer signs in")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "desktop":
        with_server(lambda s, d: run(s, d, 1280, "desktop"))
    elif mode == "phone":
        with_server(lambda s, d: run(s, d, 390, "phone"))
    else:
        print("FAIL usage: check_page_settings.py <desktop|phone>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()