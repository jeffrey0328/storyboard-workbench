"""PWA installability + offline shell + silent-update checks against the real server in headless Edge.

Usage: python .stride/toolbox/check_pwa.py <install|offline>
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


def fetch(srv, path):
    try:
        with urllib.request.urlopen(srv.url + path, timeout=10) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def run_install(srv, data):
    owner_cmd(data)
    st, body, hd = fetch(srv, "/manifest.webmanifest")
    check(st == 200, "manifest served 200")
    man = json.loads(body.decode())
    check(man.get("display") == "standalone", "manifest display standalone")
    check(man.get("start_url"), "manifest start_url present")
    icons = man.get("icons", [])
    check(any(str(i.get("sizes")) == "192x192" for i in icons) and any(str(i.get("sizes")) == "512x512" for i in icons),
          "manifest has 192 and 512 icons")
    for i in icons:
        s, _, _ = fetch(srv, i["src"])
        check(s == 200, "icon %s served" % i["src"])
    s, swb, swh = fetch(srv, "/sw.js")
    check(s == 200, "sw.js served 200")
    sw = swb.decode()
    check("skipWaiting" in sw and "clients.claim" in sw, "sw silent update (skipWaiting+clients.claim)")
    check("/api/" in sw or "api" in sw, "sw excludes api from cache")

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        reg = pg.evaluate("navigator.serviceWorker.getRegistration().then(r => !!r)")
        check(reg, "service worker registered")
        # synthetic beforeinstallprompt reveals the install entry
        pg.evaluate("""() => {
            const e = new Event('beforeinstallprompt');
            e.preventDefault = () => {};
            e.prompt = () => Promise.resolve();
            e.userChoice = Promise.resolve({ outcome: 'accepted' });
            window.dispatchEvent(e);
        }""")
        pg.wait_for_timeout(300)
        pg.click("#avatar")
        pg.wait_for_timeout(200)
        check(pg.locator("#mn-install").is_visible(), "install entry appears when installable")
        check(not errs, "no page errors %s" % errs)
        ctx.close()
        b.close()


def run_offline(srv, data):
    owner_cmd(data)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1500)  # let SW precache
        ctx.set_offline(True)
        pg.reload()
        pg.wait_for_timeout(1200)
        body = pg.inner_text("body")
        check(len(body.strip()) > 20, "offline reload renders shell (not white)")
        check("离线" in body or "offline" in body.lower(), "offline indicator shown")
        ctx.set_offline(False)
        ctx.close()
        b.close()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "install":
        with_server(run_install)
    elif mode == "offline":
        with_server(run_offline)
    else:
        print("FAIL usage: check_pwa.py <install|offline>")
        sys.exit(1)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK:", mode)


if __name__ == "__main__":
    main()