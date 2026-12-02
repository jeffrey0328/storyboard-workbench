"""Phone storyboard checks (real 390x844 viewport): five-track swipeable timeline, horizontal shot-card carousel, picture as the main part."""
import sys
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *

E = lambda pg, js: pg.evaluate("() => " + js)
vis = lambda pg, sel: pg.locator(sel).first.is_visible() if pg.locator(sel).count() else False
box = lambda pg, sel: pg.locator(sel).first.bounding_box()
W, H = 390, 844

with sync_playwright() as p:
    b, pg = open_page(p, W, H, touch=True)
    login(pg)
    pg.locator(".m-card").first.click(); pg.wait_for_timeout(900)
    cdp = pg.context.new_cdp_session(pg)

    def swipe(sel, dx):
        r = box(pg, sel); x, y = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for i in range(1, 13):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x - dx * i / 12, "y": y}]}); pg.wait_for_timeout(16)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        pg.wait_for_timeout(900)

    ctr = lambda: abs((box(pg, ".mc.sel")["x"] + box(pg, ".mc.sel")["width"] / 2) - W / 2)
    check(vis(pg, "#m-edit") and not vis(pg, "#edit") and not vis(pg, "#t-shots") and not vis(pg, "#shots"), "phone storyboard is its own page, not the desktop one")
    check(no_overflow(pg), "phone storyboard fits without sideways scroll")
    check(pg.inner_text("#m-back").strip() == "" and pg.get_attribute("#m-back", "aria-label") == "返回首页" and pg.locator("#m-back svg").count() == 1 and "首页" not in pg.inner_text("#m-edit"), "phone back button is an icon with an accessible label, no 首页 wording")
    v, c = box(pg, ".m-vid"), box(pg, "#m-comp")
    check(v["width"] >= W - 40 and v["y"] < 250, "video is pinned at the top across the full width")
    check(c["y"] + c["height"] >= H - 4 and c["y"] > H * 0.8 and box(pg, "#m-note")["height"] >= 44, "note input is fixed at the very bottom, thumb height")

    # timeline: the same five tracks as the desktop, swipeable, view-only
    labels = pg.inner_text(".m-labels")
    check(all(w in labels for w in ("画面", "卡片", "音效", "剪点", "字幕")), "phone timeline names all five tracks")
    cnt = lambda s: pg.locator("#m-tlin " + s).count()
    got = (cnt(".mtk.sh .mblk"), cnt(".mtk.cd .mblk"), cnt(".mtk.sf .mmk"), cnt(".mtk.ct .mcut"), cnt(".mtk.sb .mblk"))
    check(got == (8, 3, 5, 3, 8), "phone timeline has picture, card, sound, cut and subtitle tracks all filled %s" % (got,))
    check(E(pg, "document.getElementById('m-tlscroll').scrollWidth > document.getElementById('m-tlscroll').clientWidth * 2"), "phone timeline is wider than the screen so it can be swiped")
    shot(pg, "phone-edit")
    l0 = E(pg, "document.getElementById('m-tlscroll').scrollLeft")
    t0 = E(pg, "window.PROTO.shots.map(s => [s.s, s.e]).join()")
    swipe("#m-tlscroll", 260)
    check(E(pg, "document.getElementById('m-tlscroll').scrollLeft") > l0 + 100, "swiping the phone timeline sideways scrolls it")
    check(E(pg, "window.E.shots.map(s => [s.s, s.e]).join()") == t0, "swiping the timeline changes no shot")
    shot(pg, "phone-edit-timeline-swiped")

    # shot cards: horizontal carousel, the picture is the main part
    mc = pg.locator(".mc"); a0, a1 = mc.nth(0).bounding_box(), mc.nth(1).bounding_box()
    check(mc.count() == 8 and abs(a0["y"] - a1["y"]) < 1 and a1["x"] > a0["x"] + a0["width"] - 1, "shot cards sit side by side in one row (carousel), %d cards" % mc.count())
    check("x mandatory" in E(pg, "getComputedStyle(document.getElementById('m-list')).scrollSnapType"), "carousel uses scroll-snap")
    check(E(pg, "window.E.sel") == 1 and ctr() < 6, "the current shot card is centred")
    fr, cd = box(pg, ".mc.sel .mc-frame"), box(pg, ".mc.sel")
    check(0.42 < fr["height"] / cd["height"] < 0.58 and fr["height"] > 120 and fr["width"] > 250, "the picture takes about half of the card (%dx%d in a %d px card)" % (fr["width"], fr["height"], cd["height"]))
    below = box(pg, ".mc.sel .mc-body")["y"] > fr["y"] + fr["height"] - 2
    check(all(x in pg.inner_text(".mc.sel .mc-body") for x in ("待改", "已改", "通过")) and below, "caption, sound, status buttons and notes sit below the picture")
    pg.click('.mblk[data-uid="1"]'); pg.wait_for_timeout(700)
    shot(pg, "phone-edit-carousel")
    swipe(".mc.sel", 300)
    check(E(pg, "window.E.sel") == 2 and "镜头 2" in pg.inner_text("#m-target") and ctr() < 6, "swiping to the next card centres it and the bottom note bar now names shot 2")
    check(abs(E(pg, "window.E.t") - 6) < 0.05 and pg.locator(".mblk.hl").count() == 1 and pg.get_attribute(".mblk.hl", "data-uid") == "2", "the timeline playhead and highlight moved to shot 2")
    swipe(".mc.sel", 300)
    check(E(pg, "window.E.sel") == 3 and "镜头 3" in pg.inner_text("#m-target") and abs(E(pg, "window.E.t") - 13) < 0.05, "one more swipe goes to shot 3 and the note bar follows")
    shot(pg, "phone-edit-swiped-card")
    pg.click('.mblk[data-uid="6"]'); pg.wait_for_timeout(900)
    check(E(pg, "window.E.sel") == 6 and ctr() < 6 and "镜头 6" in pg.inner_text("#m-target"), "tapping a timeline block brings that card to the centre")
    pg.click('.mblk[data-uid="5"]'); pg.wait_for_timeout(900)
    check(E(pg, "window.E.sel") == 5 and ctr() < 6, "tapping shot 5 on the timeline selects its card")
    f5, c5 = box(pg, ".mc.sel .mc-frame"), box(pg, ".mc.sel")
    body = E(pg, "(() => { const b = document.querySelector('.mc.sel .mc-body'); return [b.scrollHeight, b.clientHeight, getComputedStyle(b).overflowY]; })()")
    check(f5["height"] > 120 and abs(c5["height"] - cd["height"]) < 2 and body[2] == "auto" and body[0] > body[1], "a card with lots of content keeps its picture and scrolls inside the card (card %d px, picture %d px)" % (c5["height"], f5["height"]))
    small = [s for s in (".mc-marks button", "#m-send", ".m-back") for e in pg.locator(s).all() if e.is_visible() and e.bounding_box()["height"] < 44]
    check(not small, "status buttons, send and back are all at least 44 px high")
    hidden = ["#rbar", "#undo", "#add-shot", ".time input", ".cctl", ".hdl", "#send", "[data-op]", "textarea", ".tools"]
    check(not any(vis(pg, s) for s in hidden), "no review bar, undo, move/delete/add, seconds boxes or timeline editing on the phone")
    pg.evaluate("() => { const b = document.querySelector('.mc.sel .mc-body'); b.scrollTop = b.scrollHeight; }"); pg.wait_for_timeout(300)
    check("需要你回答" in pg.inner_text(".mc.sel") and vis(pg, ".mc.sel .reply input"), "a question to the user shows an answer box inside the card")
    shot(pg, "phone-edit-question")
    pg.locator(".mc.sel .reply input").fill("用 37%"); pg.locator(".mc.sel .reply button").click(); pg.wait_for_timeout(200)
    check("需要你回答" not in pg.inner_text(".mc.sel"), "answering turns the note back to 待处理")

    pg.click('.mblk[data-uid="4"]'); pg.wait_for_timeout(900)
    pg.locator(".mc.sel [data-mark=已改]").click(); pg.wait_for_timeout(200)
    check(E(pg, "window.E.shots[3].mark") == "已改" and pg.locator(".mblk.m-已改").count() >= 2, "tapping a status button marks the shot, and the timeline reflects it")
    if pg.locator(".mc.sel .sfx").count():
        pg.locator(".mc.sel .sfx").first.click()
    pg.locator(".mmk").first.click()
    check("镜头 4" in pg.inner_text("#m-target"), "the bottom note bar names the selected shot")
    pg.fill("#m-note", "这里的停顿再短一点"); pg.click("#m-send"); pg.wait_for_timeout(300)
    n = E(pg, "JSON.stringify(window.E.notes[4])")
    check("停顿再短一点" in n and "待处理" in n, "sending a note adds it to the selected shot as 待处理")
    pg.wait_for_timeout(1800)
    shot(pg, "phone-edit-after-note")
    pg.click("#m-vplay"); pg.wait_for_timeout(500)
    check(E(pg, "window.E.t") > 0, "phone play button advances time")
    check(E(pg, "document.documentElement.scrollHeight <= window.innerHeight + 1"), "phone page itself does not scroll")
    pg.click("#m-back"); pg.wait_for_timeout(800)
    check(vis(pg, "#m-home"), "back arrow returns to the phone home")
    b.close()
finish()
