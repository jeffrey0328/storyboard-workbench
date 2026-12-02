"""Phone preview frame: fixed 390x844 screen centred in the desktop window, scaled down when the window is short; real narrow windows fill the screen."""
import sys
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *

box = lambda pg, sel: pg.locator(sel).first.bounding_box()
E = lambda pg, js: pg.evaluate("() => " + js)
ratio = 390 / 844


def frame(pg):
    return E(pg, "(() => { const r = document.getElementById('phone').getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })()")


def drag(pg, x0, y0, x1, y1):
    pg.mouse.move(x0, y0); pg.mouse.down(); pg.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=5); pg.mouse.move(x1, y1, steps=8); pg.mouse.up(); pg.wait_for_timeout(900)


with sync_playwright() as p:
    sizes = {}
    for (w, h, tag) in ((1280, 1000, "tall"), (1280, 700, "short")):
        b, pg = open_page(p, w, h)
        pg.click("[data-width=phone]"); pg.wait_for_timeout(400)
        fx, fy, fw, fh = frame(pg); k = E(pg, "window.scaleK()")
        sizes[tag] = (fw, fh, k)
        check(abs(fw / fh - ratio) < 0.004, "%s window %dx%d: the phone screen keeps the 390:844 shape (%.0f x %.0f px on screen)" % (tag, w, h, fw, fh))
        check(abs((fx + fw / 2) - w / 2) < 2, "%s window: the phone is centred sideways" % tag)
        bar = box(pg, "#proto")
        check(bar["y"] + bar["height"] <= fy + 1 and fy + fh <= h - 8, "%s window: the prototype control bar is outside the phone, above it, and the phone fits fully in the window" % tag)
        check(E(pg, "document.getElementById('app').clientWidth") == 390 and E(pg, "document.getElementById('phone').offsetHeight") == 844, "%s window: inside the phone the layout is a true 390 x 844 screen" % tag)
        check(pg.locator("#statusbar").is_visible() and "9:41" in pg.inner_text("#statusbar"), "%s window: the phone has a status bar on top" % tag)
        check(E(pg, "getComputedStyle(document.getElementById('phone')).borderTopLeftRadius") != "0px", "%s window: the phone screen has rounded corners" % tag)
        shot(pg, "phone-frame-login-" + tag)
        login(pg)
        check(no_overflow(pg), "%s window: phone home fits without sideways scroll" % tag)
        c0 = box(pg, ".m-card"); pf = frame(pg)
        check(0.80 <= c0["width"] / (390 * k) <= 0.90 and 0.40 <= c0["height"] / pf[3] <= 0.50, "%s window: the home card covers %.0f percent of the screen width and %.0f percent of its height" % (tag, 100 * c0["width"] / (390 * k), 100 * c0["height"] / pf[3]))
        c1 = box(pg, ".m-card >> nth=1")
        check(c1 is not None and 0 < c1["x"] - (c0["x"] + c0["width"]) < 24 * k + 1, "%s window: a sliver of the next card shows beside the current one" % tag)
        shot(pg, "phone-frame-home-" + tag)
        # mouse drag on the home carousel in the scaled frame
        r = box(pg, "#m-feed"); sel0 = E(pg, "document.getElementById('m-feed').scrollLeft")
        drag(pg, r["x"] + r["width"] - 30 * k, r["y"] + r["height"] / 2, r["x"] + 40 * k, r["y"] + r["height"] / 2)
        cc = box(pg, ".m-card >> nth=1")
        check(E(pg, "document.getElementById('m-feed').scrollLeft") > sel0 + 100 and abs(cc["x"] + cc["width"] / 2 - (r["x"] + r["width"] / 2)) < 8 * k + 2, "%s window: dragging the home carousel with the mouse moves exactly one card and snaps it to the centre" % tag)
        pg.evaluate("document.getElementById('m-feed').scrollLeft = 0"); pg.wait_for_timeout(500)
        pg.locator(".m-card").first.click(); pg.wait_for_timeout(1000)
        pf = frame(pg)
        v, tl, car = box(pg, ".m-vid"), box(pg, ".m-tl"), box(pg, "#m-list")
        share = lambda bx: bx["height"] / pf[3]
        check(0.10 <= share(v) <= 0.20 and 0.15 <= share(tl) <= 0.25 and 0.45 <= share(car) <= 0.65, "%s window: the storyboard page splits the screen into picture %.0f, timeline %.0f and cards %.0f percent of the height" % (tag, 100 * share(v), 100 * share(tl), 100 * share(car)))
        shot(pg, "phone-frame-edit-" + tag)
        # playhead drag and pan with the mouse in the scaled frame
        t0 = E(pg, "window.E.t"); hb = box(pg, ".m-head"); hx, hy = hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2
        l0 = E(pg, "document.getElementById('m-tlscroll').scrollLeft")
        drag(pg, hx, hy, hx + 100 * k, hy)
        t1 = E(pg, "window.E.t")
        check(t1 > t0 + 3 and abs(E(pg, "document.getElementById('m-tlscroll').scrollLeft") - l0) < 2, "%s window: dragging the playhead line moves the playhead (%.1f s) and not the timeline" % (tag, t1))
        sc = box(pg, "#m-tlscroll")
        drag(pg, sc["x"] + 250 * k, sc["y"] + 60 * k, sc["x"] + 90 * k, sc["y"] + 60 * k)
        pan = E(pg, "document.getElementById('m-tlscroll').scrollLeft") - l0
        check(abs(pan - 160) < 14 and E(pg, "window.E.t") == t1, "%s window: dragging elsewhere pans the timeline by the dragged distance (%.0f of 160 px) and keeps the playhead" % (tag, pan))
        # shot carousel by mouse, then expand
        s0 = E(pg, "window.E.sel"); r = box(pg, ".mc.sel")
        drag(pg, r["x"] + r["width"] - 20 * k, r["y"] + 40 * k, r["x"] + 20 * k, r["y"] + 40 * k)
        check(E(pg, "window.E.sel") == s0 + 1, "%s window: dragging the shot cards with the mouse goes to the next shot" % tag)
        pg.locator(".mc.sel .mc-head").click(); pg.wait_for_timeout(800)
        check(pg.locator(".mc.sel .mc-marks button").first.is_visible() and "open" in E(pg, "document.querySelector('.mc.sel').className"), "%s window: tapping a card still expands it in the scaled frame" % tag)
        pg.locator(".mc.sel .mc-comp input").fill("缩放后也能写"); pg.locator(".mc.sel .mc-send").click(); pg.wait_for_timeout(300)
        check("缩放后也能写" in E(pg, "JSON.stringify(window.E.notes)"), "%s window: writing and sending a note works in the scaled frame" % tag)
        shot(pg, "phone-frame-expanded-" + tag)
        b.close()
    check(abs(sizes["tall"][0] / sizes["tall"][1] - sizes["short"][0] / sizes["short"][1]) < 0.004 and sizes["short"][2] < sizes["tall"][2], "the shape is identical in both windows and only the scale differs (%.2f vs %.2f)" % (sizes["tall"][2], sizes["short"][2]))

    # real narrow window: no frame, the app fills the screen
    b, pg = open_page(p, 420, 860)
    pg.evaluate("document.querySelector('[data-width=phone]').click()"); pg.wait_for_timeout(400)
    fx, fy, fw, fh = frame(pg)
    check(not pg.locator("#statusbar").is_visible() and fw == 420 and fh == 860 and E(pg, "getComputedStyle(document.getElementById('phone')).borderTopLeftRadius") == "0px", "a real 420 px wide window shows no frame and no status bar: the app fills the screen")
    check(box(pg, "#app")["height"] == 860 and not pg.locator("#proto").evaluate("e => e.getBoundingClientRect().bottom > 0"), "the control bar is folded away so it takes no height from the screen")
    pg.click("#proto-t"); pg.wait_for_timeout(500)
    check(pg.locator("#proto").evaluate("e => e.getBoundingClientRect().bottom > 0") and pg.locator("[data-role=invited]").is_visible(), "the control bar can be pulled down from the top edge when needed")
    shot(pg, "phone-real-narrow")
    b.close()
finish()
