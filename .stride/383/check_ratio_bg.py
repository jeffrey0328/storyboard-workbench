"""Task 383: one shared page background for login, set-password and home (desktop and phone)."""
import sys, io
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *
from PIL import Image

E = lambda pg, js: pg.evaluate("() => " + js)
box = lambda pg, sel: pg.locator(sel).first.bounding_box()


def corners(pg):
    """Colours at three spots at the edge of the app area (away from every card, the bottom drawer and the avatar)."""
    a = box(pg, "#app"); im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    return [im.getpixel((int(a["x"] + dx), int(a["y"] + dy))) for dx, dy in ((5, 5), (a["width"] - 5, 5), (5, a["height"] * 0.15))]


def background_check(p, w, h, label, layouts_btn, go_setpw_js):
    b, pg = open_page(p, w, h)
    own = E(pg, "['auth','home','m-auth','m-home'].map(i => { const s = getComputedStyle(document.getElementById(i)); return s.backgroundImage + '|' + s.backgroundColor; }).join(';')")
    check(own == ";".join(["none|rgba(0, 0, 0, 0)"] * 4), "%s: the four screens carry no background of their own, they all show the one shared page background" % label)
    seen = set()
    for mode in ("login", "setpw"):
        if mode == "setpw":
            pg.evaluate(go_setpw_js); pg.wait_for_timeout(300)
        for l in (1, 2, 3):
            pg.click(layouts_btn % l); pg.wait_for_timeout(350)
            seen.update(corners(pg))
    pg.click(layouts_btn % 3); pg.evaluate("document.getElementById('go-login') && document.getElementById('go-login').click()"); pg.wait_for_timeout(300)
    shot(pg, "bg-login-wall-" + label)
    pg.click("#m-login .btn" if w < 700 else "#login-form .btn"); pg.wait_for_timeout(250)
    c = corners(pg); seen.update([c[0], c[2]])
    pg.wait_for_timeout(1600)
    shot(pg, "bg-home-" + label)
    seen.update(corners(pg))
    check(len(seen) == 1, "%s: login (3 layouts), set-password (3 layouts), the moment the login box shrinks, and the home page all show exactly the same background colour %s (while the box shrinks, the spot the moving box passes over is not sampled)" % (label, sorted(seen)[0]))
    return b, pg


with sync_playwright() as p:
    b, pg = background_check(p, 1280, 800, "desktop", '#lsw [data-l="%d"]', "document.getElementById('go-setpw').click()")
    b.close()
    b, pg = background_check(p, 390, 844, "phone", '.m-lsw [data-l="%d"]', "document.getElementById('go-setpw').click()")
    b.close()
finish()
