"""Cache management page checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_page_cache.py <desktop|phone>
Needs the server + Playwright Edge + edits/ai-talk-sample + node.
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_server import SAMPLE_ID, push, with_server
from check_auth import owner_cmd, OWNER_NAME, OWNER_PW
from playwright.sync_api import sync_playwright

fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def run(srv, data, width, tag):
    mobile = tag == "phone"
    P = "m-" if mobile else ""
    owner_cmd(data)
    push(srv)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        ctx = b.new_context(viewport={"width": width, "height": 844})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(700)
        pg.fill("#" + P + "lg-user", OWNER_NAME)
        pg.fill("#" + P + "lg-pass", OWNER_PW)
        pg.click("#" + P + "login-form button[type=submit]")
        pg.wait_for_timeout(1000)
        pg.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
        pg.wait_for_timeout(2500)  # cache it
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(800)
        pg.click("#" + P + "avatar")
        pg.wait_for_timeout(200)
        pg.click("#" + P + "mn-settings")
        pg.wait_for_timeout(500)
        check(pg.locator("#" + P + "cache-list [data-cache-id]").count() >= 1, tag + ": cache list shows cached edit")
        check(pg.inner_text("#" + P + "cache-used").strip() != "", tag + ": total usage shown")
        check(pg.inner_text("#" + P + "cache-cap").strip() != "", tag + ": cap shown")
        # keep toggle
        pg.click("#" + P + 'cache-list [data-act="keep"]')
        pg.wait_for_timeout(400)
        check("已保留" in pg.inner_text("#" + P + "cache-list"), tag + ": keep marks 已保留")
        # clear one -> offline home no longer lists it
        pg.click("#" + P + 'cache-list [data-act="clear"]')
        pg.wait_for_timeout(600)
        check(pg.locator("#" + P + "cache-list [data-cache-id]").count() == 0, tag + ": clear one empties list")
        ctx.set_offline(True)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        check(pg.locator("#stage .cv").count() == 0 if not mobile else pg.locator("#m-feed .m-card").count() == 0,
              tag + ": cleared edit not openable offline")
        ctx.set_offline(False)
        # re-cache then clear all
        pg.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
        pg.wait_for_timeout(2000)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(600)
        pg.click("#" + P + "avatar")
        pg.wait_for_timeout(200)
        pg.click("#" + P + "mn-settings")
        pg.wait_for_timeout(400)
        pg.click("#" + P + "cache-clear-all")
        pg.wait_for_timeout(600)
        check(pg.locator("#" + P + "cache-list [data-cache-id]").count() == 0, tag + ": clear all empties list")
        check(not errs, tag + ": no page errors %s" % errs)
        ctx.close()
        b.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "desktop":
        with_server(lambda s, d: run(s, d, 1280, "desktop"))
    elif mode == "phone":
        with_server(lambda s, d: run(s, d, 390, "phone"))
    else:
        print("FAIL usage: check_page_cache.py <desktop|phone>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()