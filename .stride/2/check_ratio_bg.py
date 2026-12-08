"""Task 383: the warm halo is written once; login layout 1 and both home pages paint it; login layouts keep their 50e553e look."""
import sys, pathlib
sys.path.insert(0, pathlib.Path(__file__).parent.as_posix())
from _h import *

PROTO = pathlib.Path(__file__).parent / "prototype"
E = lambda pg, js: pg.evaluate("() => " + js)
bg = lambda pg, sel: E(pg, "getComputedStyle(document.querySelector('%s')).backgroundImage" % sel)
disp = lambda pg, sel: E(pg, "getComputedStyle(document.querySelector('%s')).display" % sel)
box = lambda pg, sel: pg.locator(sel).first.bounding_box()

halo_defs = sum(f.read_text(encoding="utf-8").count("radial-gradient(60% 50% at 50% 45%") for f in PROTO.glob("*.css"))
check(halo_defs == 1, "the warm halo gradient is written once in the stylesheets (found %d)" % halo_defs)


def desktop(p):
    b, pg = open_page(p, 1280, 800)
    halo = bg(pg, "#auth")
    check(halo.startswith("radial-gradient") and bg(pg, "#home") == halo and bg(pg, "#m-home") == halo,
          "desktop login layout 1, desktop home and phone home all paint the same halo")
    pg.evaluate("document.getElementById('go-setpw').click()"); pg.wait_for_timeout(300)
    for l in (1, 2, 3):
        pg.click('#lsw [data-l="%d"]' % l); pg.wait_for_timeout(350)
        check(bg(pg, "#auth") == (halo if l == 1 else "none"),
              "desktop set-password layout %d: halo on layout 1 only, as in 50e553e" % l)
    pg.evaluate("document.getElementById('go-login').click()"); pg.wait_for_timeout(300)
    for l in (2, 3):
        pg.click('#lsw [data-l="%d"]' % l); pg.wait_for_timeout(350)
        check(bg(pg, "#auth") == "none", "desktop login layout %d: no halo, as in 50e553e" % l)
    w, a = box(pg, "#auth .wall"), box(pg, "#app")
    check(w["width"] >= a["width"] and w["height"] >= a["height"] * 0.9,
          "desktop login layout 3: the cover wall fills the screen")
    shot(pg, "bg-login-3-desktop")
    pg.click('#lsw [data-l="1"]'); pg.wait_for_timeout(350)
    check(bg(pg, "#auth") == halo, "desktop login layout 1 paints the halo")
    shot(pg, "bg-login-1-desktop")
    pg.click("#login-form .btn"); pg.wait_for_timeout(1700)
    check(pg.is_visible("#home") and bg(pg, "#home") == halo, "after login the desktop home page paints the halo")
    shot(pg, "bg-home-desktop")
    b.close()
    return halo


def phone(p, halo):
    b, pg = open_page(p, 390, 844)
    for l in (1, 2, 3):
        pg.click('.m-lsw [data-l="%d"]' % l); pg.wait_for_timeout(350)
        want = "none" if l == 2 else "grid"
        check(disp(pg, ".m-wall") == want,
              "phone login layout %d: cover wall %s, as in 50e553e" % (l, "hidden" if l == 2 else "shown"))
    pg.click('.m-lsw [data-l="3"]'); pg.wait_for_timeout(350)
    w, a = box(pg, ".m-wall"), box(pg, "#app")
    check(w["width"] >= a["width"] * 0.9 and w["height"] >= a["height"] * 0.4,
          "phone login layout 3: the cover wall covers the screen")
    pg.click('.m-lsw [data-l="1"]'); pg.wait_for_timeout(350)
    shot(pg, "bg-login-1-phone")
    login(pg)
    check(pg.is_visible("#m-home") and bg(pg, "#m-home") == halo, "phone home page paints the halo")
    shot(pg, "bg-home-phone")
    b.close()


with sync_playwright() as p:
    halo = desktop(p)
    phone(p, halo)
finish()
