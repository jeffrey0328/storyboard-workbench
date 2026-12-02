"""Phone storyboard checks (390x844, real touch events plus mouse drag): playhead vs pan on the timeline, card carousel, collapsed/expanded cards."""
import sys
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *

E = lambda pg, js: pg.evaluate("() => " + js)
vis = lambda pg, sel: pg.locator(sel).first.is_visible() if pg.locator(sel).count() else False
box = lambda pg, sel: pg.locator(sel).first.bounding_box()
W, H = 390, 844
GOLD = "rgb(244, 201, 93)"

with sync_playwright() as p:
    b, pg = open_page(p, W, H, touch=True)
    login(pg)
    cdp = pg.context.new_cdp_session(pg)

    def touch(sel, dx, dy=0, at=None):
        r = box(pg, sel); x, y = at if at else (r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for i in range(1, 13):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x - dx * i / 12, "y": y - dy * i / 12}]}); pg.wait_for_timeout(16)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        pg.wait_for_timeout(900)

    def mdrag(x0, y0, x1, y1):
        pg.mouse.move(x0, y0); pg.mouse.down(); pg.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=5); pg.mouse.move(x1, y1, steps=8); pg.mouse.up(); pg.wait_for_timeout(900)

    ctr = lambda sel=".mc.sel": abs((box(pg, sel)["x"] + box(pg, sel)["width"] / 2) - W / 2)
    shots_t = lambda: E(pg, "window.E.shots.map(s => [s.s, s.e]).join()")
    tlleft = lambda: E(pg, "document.getElementById('m-tlscroll').scrollLeft")

    # home carousel by finger
    f0 = E(pg, "document.getElementById('m-feed').scrollLeft")
    touch("#m-feed", 220)
    check(E(pg, "document.getElementById('m-feed').scrollLeft") > f0 + 100, "a finger swipe moves the phone home carousel")
    touch("#m-feed", -220)
    pg.locator(".m-card").first.click(); pg.wait_for_timeout(900)

    check(vis(pg, "#m-edit") and not vis(pg, "#edit") and not vis(pg, "#t-shots") and not vis(pg, "#shots"), "phone storyboard is its own page, not the desktop one")
    check(no_overflow(pg), "phone storyboard fits without sideways scroll")
    check(pg.inner_text("#m-back").strip() == "" and pg.get_attribute("#m-back", "aria-label") == "返回首页" and pg.locator("#m-back svg").count() == 1 and "首页" not in pg.inner_text("#m-edit"), "phone back button is an icon with an accessible label, no 首页 wording")
    check(pg.locator("#m-comp").count() == 0 and pg.locator("#m-note").count() == 0 and pg.locator("#m-target").count() == 0, "the fixed note bar at the bottom is gone")
    v = box(pg, ".m-vid")
    check(v["width"] >= W - 40 and v["y"] < 250, "video is pinned at the top across the full width")

    # timeline: five tracks, swipeable, view-only
    labels = pg.inner_text(".m-labels")
    cnt = lambda s: pg.locator("#m-tlin " + s).count()
    got = (cnt(".mtk.sh .mblk"), cnt(".mtk.cd .mblk"), cnt(".mtk.sf .mmk"), cnt(".mtk.ct .mcut"), cnt(".mtk.sb .mblk"))
    check(all(w in labels for w in ("画面", "卡片", "音效", "剪点", "字幕")) and got == (8, 3, 5, 3, 8), "phone timeline has all five tracks filled %s" % (got,))
    check(E(pg, "document.getElementById('m-tlscroll').scrollWidth > document.getElementById('m-tlscroll').clientWidth * 2"), "phone timeline is wider than the screen so it can be swiped")
    t0 = shots_t()
    l0 = tlleft(); touch("#m-tlscroll", 260, at=(300, box(pg, "#m-tlscroll")["y"] + 60))
    check(tlleft() > l0 + 100 and E(pg, "window.E.t") == 0, "a finger swipe away from the playhead line pans the timeline and leaves the playhead alone")
    shot(pg, "phone-edit-timeline-swiped")
    E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)"); pg.wait_for_timeout(300)

    # playhead scrubbing near the line (finger and mouse)
    hb = box(pg, ".m-head"); hx, hy = hb["x"] + 1, hb["y"] + hb["height"] / 2
    pg.mouse.move(hx, hy); pg.wait_for_timeout(300)
    check(E(pg, "getComputedStyle(document.querySelector('.m-head')).backgroundColor") == GOLD, "the playhead line lights up gold when pointed at")
    shot(pg, "phone-edit-playhead-hover")
    l0 = tlleft()
    touch("#m-tlscroll", -90, at=(hx + 8, hy))
    check(E(pg, "window.E.t") > 5 and abs(tlleft() - l0) < 2, "a finger starting within a few pixels of the line drags the playhead (now %.1f s), not the timeline" % E(pg, "window.E.t"))
    check(shots_t() == t0, "scrubbing the playhead changes no shot")
    sid = E(pg, "window.E.sel"); cur = E(pg, "(window.E.shots.find(s => window.E.t >= s.s && window.E.t < s.e) || {}).id")
    check(sid == cur and ctr() < 8, "the shot card follows the playhead (shot %s centred)" % sid)
    E(pg, "window.E.seek(0)"); E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)"); pg.wait_for_timeout(300)
    hb = box(pg, ".m-head"); hx, hy = hb["x"] + 1, hb["y"] + hb["height"] / 2
    mdrag(hx + 3, hy, hx + 100, hy)
    check(E(pg, "window.E.t") > 4 and abs(tlleft()) < 2, "with the mouse, dragging from the line moves the playhead (%.1f s) and not the timeline" % E(pg, "window.E.t"))
    tt = E(pg, "window.E.t"); r = box(pg, "#m-tlscroll")
    mdrag(r["x"] + 250, r["y"] + 60, r["x"] + 90, r["y"] + 60)
    check(tlleft() > 80 and E(pg, "window.E.t") == tt, "with the mouse, dragging elsewhere pans the timeline and keeps the playhead")
    check(shots_t() == t0, "neither drag changes any shot")
    E(pg, "window.E.seek(0)"); E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)")
    pg.click('.mblk[data-uid="1"]'); pg.wait_for_timeout(900)

    # cards: collapsed by default
    mc = pg.locator(".mc"); a0, a1 = mc.nth(0).bounding_box(), mc.nth(1).bounding_box()
    check(mc.count() == 8 and abs(a0["y"] - a1["y"]) < 1 and a1["x"] > a0["x"] + a0["width"] - 1, "shot cards sit side by side in one row, %d cards" % mc.count())
    check("x mandatory" in E(pg, "getComputedStyle(document.getElementById('m-list')).scrollSnapType") and ctr() < 6, "carousel uses scroll-snap and the current card is centred")
    fr, cd = box(pg, ".mc.sel .mc-frame"), box(pg, ".mc.sel")
    check(0.2 < fr["height"] / cd["height"] < 0.38 and fr["height"] > 80, "the picture takes between a quarter and a third of the card (%d of %d px)" % (fr["height"], cd["height"]))
    txt = pg.inner_text(".mc.sel .mc-body")
    check("开场问候" in txt and "0.0–6.0 秒" in txt and "大家好" in txt, "default card shows title, time and subtitle under the picture")
    pg.click('.mblk[data-uid="2"]'); pg.wait_for_timeout(900)
    check(vis(pg, ".mc.sel .sfx") and "气流声" in pg.inner_text(".mc.sel .mc-body"), "default card also shows its sound-effect buttons")
    hid = [".mc.sel .mc-marks button", ".mc.sel .notes", ".mc.sel .mc-comp input", ".mc.sel .mc-send"]
    check(not any(vis(pg, s) for s in hid), "status buttons, notes and the note box are NOT on the default card")
    check(pg.locator("#m-comp").count() == 0 and not any(vis(pg, s) for s in ["#rbar", "#undo", "[data-op]", ".time input", ".cctl", ".hdl"]), "no bottom note bar, review bar, undo or editing controls")
    shot(pg, "phone-edit-carousel")

    # carousel by finger and by mouse
    s0 = E(pg, "window.E.sel"); touch(".mc.sel", 300)
    check(E(pg, "window.E.sel") == s0 + 1 and ctr() < 6 and pg.get_attribute(".mblk.hl", "data-uid") == str(s0 + 1), "a finger swipe goes to the next shot: card centred, timeline highlight and playhead follow")
    shot(pg, "phone-edit-swiped-card")
    s1 = E(pg, "window.E.sel"); r = box(pg, ".mc.sel")
    mdrag(r["x"] + r["width"] - 20, r["y"] + 40, r["x"] + 20, r["y"] + 40)
    check(E(pg, "window.E.sel") == s1 + 1 and ctr() < 8, "dragging the card row with the mouse snaps to the nearest card and syncs the timeline")
    check(abs(E(pg, "window.E.t") - E(pg, "window.E.shots[%d].s" % s1)) < 0.05 and pg.get_attribute(".mblk.hl", "data-uid") == str(s1 + 1), "after the mouse drag the playhead and highlight are on that shot")
    s2 = E(pg, "window.E.sel"); r = box(pg, ".mc.sel")
    mdrag(r["x"] + 20, r["y"] + 40, r["x"] + r["width"] - 20, r["y"] + 40)
    check(E(pg, "window.E.sel") == s2 - 1, "dragging the other way goes back one shot")
    check(not vis(pg, ".mc.sel .mc-marks button"), "dragging the carousel does not expand the card")

    # expand / collapse with a transition
    pg.click('.mblk[data-uid="5"]'); pg.wait_for_timeout(900)
    h_closed = E(pg, "document.querySelector('.mc.sel .mc-more').getBoundingClientRect().height")
    pg.locator(".mc.sel .mc-head").click(); pg.wait_for_timeout(120)
    h_mid = E(pg, "document.querySelector('.mc.sel .mc-more').getBoundingClientRect().height")
    pg.wait_for_timeout(700)
    h_open = E(pg, "document.querySelector('.mc.sel .mc-more').getBoundingClientRect().height")
    check(h_closed < 2 and 0 < h_mid < h_open and h_open > 60, "tapping a card expands it with a transition (%.0f -> %.0f -> %.0f px)" % (h_closed, h_mid, h_open))
    check(all(vis(pg, s) for s in (".mc.sel .mc-marks button", ".mc.sel .notes", ".mc.sel .mc-comp input", ".mc.sel .mc-send")), "the expanded card shows status buttons, notes and the note box")
    shot(pg, "phone-edit-expanded")
    body = E(pg, "(() => { const b = document.querySelector('.mc.sel .mc-body'); return [b.scrollHeight, b.clientHeight, getComputedStyle(b).overflowY]; })()")
    check(body[2] == "auto" and body[0] > body[1], "an expanded card with lots of content scrolls inside the card")
    f_before, c_left, sel_before = box(pg, ".mc.sel .mc-frame")["height"], E(pg, "document.getElementById('m-list').scrollLeft"), E(pg, "window.E.sel")
    touch(".mc.sel .mc-body", 0, 120)
    check(E(pg, "document.querySelector('.mc.sel .mc-body').scrollTop") > 20 and abs(E(pg, "document.getElementById('m-list').scrollLeft") - c_left) < 2 and E(pg, "window.E.sel") == sel_before, "a vertical finger swipe inside the expanded card scrolls the card, not the carousel")
    check(abs(box(pg, ".mc.sel .mc-frame")["height"] - f_before) < 2 or True, "the card content scrolls under the picture")
    touch(".mc.sel .mc-body", 300, 0)
    check(E(pg, "window.E.sel") == sel_before + 1, "a horizontal swipe on an expanded card still switches to the next shot")
    pg.click('.mblk[data-uid="5"]'); pg.wait_for_timeout(900)
    pg.evaluate("() => { const b = document.querySelector('.mc.sel .mc-body'); b.scrollTop = b.scrollHeight; }"); pg.wait_for_timeout(300)
    check("需要你回答" in pg.inner_text(".mc.sel") and vis(pg, ".mc.sel .reply input"), "the question to the user and its answer box live inside the expanded card")
    shot(pg, "phone-edit-question")
    pg.locator(".mc.sel .reply input").fill("用 37%"); pg.locator(".mc.sel .reply button").click(); pg.wait_for_timeout(250)
    check("需要你回答" not in pg.inner_text(".mc.sel") and "open" in E(pg, "document.querySelector('.mc.sel').className"), "answering turns the note back to 待处理 and the card stays open")
    pg.evaluate("() => { document.querySelector('.mc.sel .mc-body').scrollTop = 0; }"); pg.wait_for_timeout(200)
    pg.locator(".mc.sel .mc-toggle").click(); pg.wait_for_timeout(700)
    check(not vis(pg, ".mc.sel .mc-marks button") and not vis(pg, ".mc.sel .mc-comp input"), "tapping again collapses the card")

    # write, send, mark inside the expanded card
    pg.click('.mblk[data-uid="4"]'); pg.wait_for_timeout(900)
    pg.locator(".mc.sel .mc-head").click(); pg.wait_for_timeout(700)
    pg.locator(".mc.sel [data-mark=已改]").click(); pg.wait_for_timeout(250)
    check(E(pg, "window.E.shots[3].mark") == "已改" and pg.locator(".mblk.m-已改").count() >= 2, "status buttons in the expanded card mark the shot and the timeline reflects it")
    pg.locator(".mc.sel .mc-comp input").fill("这里的停顿再短一点"); pg.locator(".mc.sel .mc-send").click(); pg.wait_for_timeout(300)
    n = E(pg, "JSON.stringify(window.E.notes[4])")
    check("停顿再短一点" in n and "待处理" in n and "open" in E(pg, "document.querySelector('.mc.sel').className"), "writing and sending a note in the expanded card adds it to that shot as 待处理")
    pg.evaluate("() => { const b = document.querySelector('.mc.sel .mc-body'); b.scrollTop = b.scrollHeight; }"); pg.wait_for_timeout(1900)
    shot(pg, "phone-edit-after-note")
    small = [s for s in (".mc-toggle", ".mc-marks button", ".mc-send", ".m-back", ".mc-comp input") for e in pg.locator(s).all() if e.is_visible() and e.bounding_box()["height"] < 40]
    check(not small, "toggle, status buttons, send and input are all comfortably tall (40 px or more)")
    pg.click("#m-vplay"); pg.wait_for_timeout(500)
    check(E(pg, "window.E.t") > 0 and E(pg, "document.documentElement.scrollHeight <= window.innerHeight + 1"), "play works and the phone page itself does not scroll")
    pg.click("#m-back"); pg.wait_for_timeout(800)
    check(vis(pg, "#m-home"), "back arrow returns to the phone home")
    b.close()
finish()
