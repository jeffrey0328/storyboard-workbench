"""Page registration (register-as-owner) checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_page_register.py <desktop|phone>
Needs only the server + Playwright Edge (no sample footage, no node).
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import with_server
from playwright.sync_api import sync_playwright

fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def run(srv, data, width, tag):
    mobile = tag == "phone"
    P = "m-" if mobile else ""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel="msedge")
        ctx = browser.new_context(viewport={"width": width, "height": 844})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(900)
        check(pg.locator("#" + P + "auth").is_visible(), tag + ": login page shown")
        pg.click("#" + P + "to-register")
        pg.wait_for_timeout(300)
        check(pg.locator("#" + P + "register-form").is_visible(), tag + ": register form reachable from login")

        # short password refused with Chinese reason
        pg.fill("#" + P + "rg-name", "新主人甲")
        pg.fill("#" + P + "rg-1", "abc")
        pg.click("#" + P + "register-form button[type=submit]")
        pg.wait_for_timeout(400)
        check("密码至少 8 位" in pg.inner_text("#" + P + "rg-err"), tag + ": short password Chinese error")

        # register succeeds -> owner home, empty with create guidance
        pg.fill("#" + P + "rg-1", "register-pass-123")
        pg.click("#" + P + "register-form button[type=submit]")
        pg.wait_for_timeout(1200)
        check(pg.locator("#" + P + "home").is_visible(), tag + ": landed on home after register")
        cards = pg.locator("#stage .cv").count() if not mobile else pg.locator("#m-feed .m-card").count()
        check(cards == 0, tag + ": new owner home is empty")
        check(pg.locator("#" + P + "empty-create").is_visible(), tag + ": empty home shows create guidance")

        # create first edit via guidance -> appears in carousel
        pg.click("#" + P + "empty-create")
        pg.wait_for_timeout(300)
        pg.fill("#dlg-in", "我的第一条")
        pg.click("#dlg button[type=submit]")
        pg.wait_for_timeout(900)
        cards = pg.locator("#stage .cv").count() if not mobile else pg.locator("#m-feed .m-card").count()
        check(cards == 1, tag + ": first edit appears after create")
        check(not errs, tag + ": no page errors %s" % errs)
        ctx.close()

        # duplicate name refused (fresh context, same name)
        ctx2 = browser.new_context(viewport={"width": width, "height": 844})
        pg2 = ctx2.new_page()
        pg2.goto(srv.url + "/index.html")
        pg2.wait_for_timeout(700)
        pg2.click("#" + P + "to-register")
        pg2.fill("#" + P + "rg-name", "新主人甲")
        pg2.fill("#" + P + "rg-1", "register-pass-123")
        pg2.click("#" + P + "register-form button[type=submit]")
        pg2.wait_for_timeout(500)
        check("这个名字已经有人用了" in pg2.inner_text("#" + P + "rg-err"), tag + ": duplicate name Chinese error")
        ctx2.close()
        browser.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "desktop":
        with_server(lambda s, d: run(s, d, 1280, "desktop"))
    elif mode == "phone":
        with_server(lambda s, d: run(s, d, 390, "phone"))
    else:
        print("FAIL usage: check_page_register.py <desktop|phone>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()