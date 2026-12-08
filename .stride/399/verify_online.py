"""Task 399 wrap-up verification: server-served pages hide the preview bar.

Run: python .stride/399/verify_online.py
Needs edits/ai-talk-sample and node on PATH (pushes the sample edit).
"""
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".stride" / "toolbox"))
from check_server import SAMPLE_ID, auth, get_json, push, with_server
from check_auth import OWNER_NAME, OWNER_PW, login, owner_cmd, set_cookie
from playwright.sync_api import sync_playwright

SPY = ("window.__plays=[];(function(){var p=HTMLMediaElement.prototype.play;"
       "HTMLMediaElement.prototype.play=function(){try{window.__plays.push(this.currentSrc||this.src||'')}catch(e){}"
       "return p.apply(this,arguments).catch(function(){})}})();")
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def run(srv, data):
    r = owner_cmd(data)
    if r.returncode != 0:
        raise SystemExit("create-owner failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    push(srv)
    st, body = get_json(srv.url + "/api/edits/" + SAMPLE_ID, auth(srv))
    duration = (body.get("edit") or {}).get("D")
    st, h, b = login(srv, OWNER_NAME, OWNER_PW)
    cookie = set_cookie(h).split(";")[0].strip()
    token = cookie.split("=", 1)[1]

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)

        # sign-in page: no preview bar either
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1000)
        check(not pg.locator("#proto").is_visible(), "sign-in: preview bar hidden")
        check(not errs, "sign-in: no page errors %s" % errs)
        ctx.close()

        for width, narrow in ((1280, False), (390, True)):
            ctx = browser.new_context(viewport={"width": width, "height": 844})
            ctx.add_init_script(SPY + "try{sessionStorage.setItem('sb-preview-width','phone')}catch(e){}")
            ctx.add_cookies([{"name": "sbw_session", "value": token, "url": srv.url}])
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(srv.url + "/index.html")
            pg.wait_for_timeout(1200)
            check(not pg.locator("#proto").is_visible(), "%d: preview bar hidden on home" % width)
            check(pg.evaluate("document.body.classList.contains('phone')") is False,
                  "%d: old phone preview choice has no effect" % width)
            check(pg.evaluate("document.getElementById('app').classList.contains('narrow')") is narrow,
                  "%d: layout follows the window width" % width)
            check(not errs, "%d: home no page errors %s" % (width, errs))

            pg.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
            pg.wait_for_timeout(1800)
            check(not pg.locator("#proto").is_visible(), "%d: preview bar hidden on edit page" % width)
            check(not errs, "%d: edit no page errors %s" % (width, errs))

            if width == 1280:
                ruler = pg.locator("#ruler").bounding_box()
                timeline = pg.locator("#tlscroll").bounding_box()
                click_x = timeline["x"] + timeline["width"] / 2
                pg.mouse.click(click_x, ruler["y"] + ruler["height"] / 2)
                pg.wait_for_timeout(500)
                expected = (click_x - ruler["x"]) / ruler["width"] * duration
                t = pg.evaluate("document.getElementById('v').currentTime")
                check(abs(t - expected) < 1.5, "desktop: clicking the timeline seeks the video (%.2f/%.2f)" % (t, expected))
                t0 = pg.evaluate("document.getElementById('v').currentTime")
                pg.click("#vplay")
                pg.wait_for_timeout(800)
                check(not pg.evaluate("document.getElementById('v').paused"), "desktop: play button starts the video")
                check(pg.evaluate("document.getElementById('v').currentTime") > t0, "desktop: playback advances")
                pg.click("#vplay")
                pg.wait_for_timeout(300)
                check(pg.evaluate("document.getElementById('v').paused"), "desktop: play button pauses the video")
            ctx.close()
        browser.close()


with_server(run)
if fails:
    print("FAIL:", len(fails), "checks failed")
    sys.exit(1)
print("OK: online pages hide the preview bar, playback and seek work")