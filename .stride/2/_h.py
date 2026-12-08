"""Shared helpers for the task-383 prototype browser checks (headless Edge)."""
import pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
URL = (HERE / "prototype" / "index.html").as_uri()
EVID = HERE / "evidence"
EVID.mkdir(exist_ok=True)
fails, errors = [], []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def open_page(p, w=1280, h=800, reduced=False, touch=False):
    b = p.chromium.launch(channel="msedge")
    ctx = b.new_context(viewport={"width": w, "height": h},
                        reduced_motion="reduce" if reduced else "no-preference", has_touch=touch, is_mobile=touch)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(URL)
    pg.wait_for_timeout(400)
    return b, pg


def shot(pg, name):
    pg.screenshot(path=str(EVID / (name + ".png")))


def no_overflow(pg):
    """Nothing in the visible screen is wider than the frame (no sideways scroll)."""
    return pg.evaluate("""() => { const a = document.getElementById('app');
      return a.scrollWidth <= a.clientWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; }""")


def login(pg, wait=1700):
    narrow = pg.viewport_size["width"] < 700 or pg.evaluate("document.body.classList.contains('phone')")
    pg.click("#m-login .btn" if narrow else "#login-form .btn")
    pg.wait_for_timeout(wait)


def finish():
    check(not errors, "no page errors or console errors: " + "; ".join(errors[:3]))
    print("FAILS:", len(fails))
    raise SystemExit(1 if fails else 0)
