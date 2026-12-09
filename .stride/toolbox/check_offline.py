"""Offline cache playback + per-account isolation checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_offline.py <playback|isolation>
Needs the server + Playwright Edge + edits/ai-talk-sample + node (pushes the sample).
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


def login(pg, srv, name, pw):
    pg.goto(srv.url + "/index.html")
    pg.wait_for_timeout(700)
    pg.fill("#lg-user", name)
    pg.fill("#lg-pass", pw)
    pg.click("#login-form button[type=submit]")
    pg.wait_for_timeout(1000)


def run_playback(srv, data):
    owner_cmd(data)
    push(srv)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        login(pg, srv, OWNER_NAME, OWNER_PW)
        pg.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
        pg.wait_for_timeout(2500)  # let SW cache video/frames/data
        cached = pg.evaluate("caches.keys().then(ks => ks.length)")
        check(cached >= 1, "SW created cache stores after viewing")
        ctx.set_offline(True)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        check(pg.locator("#stage .cv").count() >= 1, "offline home lists the cached edit")
        check("离线" in pg.inner_text("body"), "offline indicator on home")
        pg.locator("#stage .cv").first.click()
        pg.wait_for_timeout(1500)
        check(pg.locator("#v").count() == 1, "offline edit page opens with video")
        t0 = pg.evaluate("document.getElementById('v').currentTime")
        pg.click("#vplay")
        pg.wait_for_timeout(1200)
        t1 = pg.evaluate("document.getElementById('v').currentTime")
        check(t1 > t0, "offline video plays from cache (%.2f->%.2f)" % (t0, t1))
        check(pg.locator(".frames img").count() >= 1, "offline frames visible")
        check(pg.locator("#t-shots .blk").count() >= 1, "offline timeline visible")
        # write attempt shows needs-network hint
        pg.evaluate("window.SBW && window.SBW.saveComment && window.SBW.saveComment('%s', 1, '离线写', true).catch(e => { window.__werr = e.message; })" % SAMPLE_ID)
        pg.wait_for_timeout(600)
        werr = pg.evaluate("window.__werr || ''")
        check("联网" in werr or "离线" in werr, "offline write gives needs-network hint: %s" % werr)
        check(not errs, "no page errors %s" % errs)
        ctx.close()
        b.close()


def run_isolation(srv, data):
    owner_cmd(data)
    push(srv)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        # user A caches
        ca = b.new_context(viewport={"width": 1280, "height": 800})
        pa = ca.new_page()
        login(pa, srv, OWNER_NAME, OWNER_PW)
        pa.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
        pa.wait_for_timeout(2500)
        ca.set_offline(True)
        pa.goto(srv.url + "/index.html")
        pa.wait_for_timeout(1000)
        check(pa.locator("#stage .cv").count() >= 1, "A offline sees own cache")
        ca.close()
        # user B (fresh register) offline sees nothing of A
        cb = b.new_context(viewport={"width": 1280, "height": 800})
        pb = cb.new_page()
        pb.goto(srv.url + "/index.html")
        pb.wait_for_timeout(600)
        # register B online first
        pb.click("#to-register")
        pb.fill("#rg-name", "隔离乙")
        pb.fill("#rg-1", "register-pass-123")
        pb.click("#register-form button[type=submit]")
        pb.wait_for_timeout(1000)
        cb.set_offline(True)
        pb.goto(srv.url + "/index.html")
        pb.wait_for_timeout(1200)
        check(pb.locator("#stage .cv").count() == 0, "B offline does not see A's cache")
        cb.close()
        b.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "playback":
        with_server(run_playback)
    elif mode == "isolation":
        with_server(run_isolation)
    else:
        print("FAIL usage: check_offline.py <playback|isolation>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()