"""Phone storyboard checks (390x844, real touch events plus mouse drag): big picture, shared timeline drag, compact side-by-side cards, browsing without moving the timeline, full-screen card page."""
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

    ctr = lambda sel: abs((box(pg, sel)["x"] + box(pg, sel)["width"] / 2) - W / 2)
    card = lambda uid: '.mc[data-uid="%d"]' % uid
    tlleft = lambda: E(pg, "document.getElementById('m-tlscroll').scrollLeft")
    lleft = lambda: E(pg, "document.getElementById('m-list').scrollLeft")
    hl = lambda: pg.get_attribute(".mblk.hl", "data-uid")

    # home depth carousel by finger
    c_before = box(pg, ".m-card.cur")
    touch("#m-feed", 150)
    check("cur" in E(pg, "document.querySelectorAll('.m-card')[1].className") and abs(box(pg, ".m-card.cur")["x"] - c_before["x"]) < 8, "a finger swipe on the phone home carousel brings the next card to the centre")
    touch("#m-feed", -150)
    pg.locator(".m-card.cur").click(); pg.wait_for_timeout(900)

    check(vis(pg, "#m-edit") and not vis(pg, "#edit") and not vis(pg, "#shots"), "phone storyboard is its own page, not the desktop one")
    check(no_overflow(pg), "phone storyboard fits without sideways scroll")
    check(pg.inner_text("#m-back").strip() == "" and pg.get_attribute("#m-back", "aria-label") == "返回首页" and pg.locator("#m-back svg").count() == 1, "phone back button is an icon with an accessible label")
    check(pg.locator("#m-comp").count() == 0, "there is no fixed note bar at the bottom")
    v = box(pg, ".m-vid"); sc_h = box(pg, "#m-edit")["height"]
    check(v["height"] >= 420 and v["height"] >= sc_h * 0.5 and v["width"] >= W - 40, "the video picture takes at least half of the phone screen (%d of %d px)" % (v["height"], sc_h))
    tl, ca = box(pg, ".m-tl"), box(pg, "#m-list")
    check(tl["y"] > v["y"] + v["height"] and ca["y"] > tl["y"] + tl["height"] - 1 and ca["y"] + ca["height"] <= box(pg, "#m-edit")["y"] + sc_h + 1, "the timeline and the cards sit below the picture and are fully on screen")

    labels = pg.inner_text(".m-labels"); cnt = lambda s: pg.locator("#m-tlin " + s).count()
    got = (cnt(".mtk.sh .mblk"), cnt(".mtk.cd .mblk"), cnt(".mtk.sf .mmk"), cnt(".mtk.ct .mcut"), cnt(".mtk.sb .mblk"))
    check(all(w in labels for w in ("画面", "卡片", "音效", "剪点", "字幕")) and got == (8, 3, 5, 3, 8), "phone timeline still has all five tracks filled %s" % (got,))
    times = lambda: E(pg, "window.E.shots.map(s => [s.s, s.e]).join()"); t0 = times()
    l0 = tlleft(); touch("#m-tlscroll", 260, at=(300, box(pg, "#m-tlscroll")["y"] + 60))
    check(tlleft() > l0 + 100 and E(pg, "window.E.t") == 0, "a finger swipe away from the playhead line pans the timeline and leaves the playhead alone")
    E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)"); pg.wait_for_timeout(300)

    # the same drag code as on the desktop: near the line moves the playhead, elsewhere pans, the edge scrolls
    hb = box(pg, ".m-head"); hx, hy = hb["x"] + 1, hb["y"] + hb["height"] / 2
    pg.mouse.move(hx + 5, hy); pg.wait_for_timeout(300)
    check(E(pg, "getComputedStyle(document.querySelector('.m-head')).backgroundColor") == GOLD, "the playhead line lights up gold when the mouse is near it")
    shot(pg, "phone-edit-playhead-hover")
    l0 = tlleft(); touch("#m-tlscroll", -90, at=(hx + 8, hy))
    check(E(pg, "window.E.t") > 5 and abs(tlleft() - l0) < 2, "a finger starting near the line drags the playhead (now %.1f s), not the timeline" % E(pg, "window.E.t"))
    E(pg, "window.E.seek(0)"); E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)"); pg.wait_for_timeout(300)
    hb = box(pg, ".m-head"); hx, hy = hb["x"] + 1, hb["y"] + hb["height"] / 2
    mdrag(hx + 3, hy, hx + 100, hy)
    check(E(pg, "window.E.t") > 4 and abs(tlleft()) < 2, "with the mouse, dragging from the line moves the playhead (%.1f s) and not the timeline" % E(pg, "window.E.t"))
    tt = E(pg, "window.E.t"); r = box(pg, "#m-tlscroll")
    mdrag(r["x"] + 250, r["y"] + 60, r["x"] + 90, r["y"] + 60)
    check(tlleft() > 80 and E(pg, "window.E.t") == tt, "with the mouse, dragging elsewhere pans the timeline and keeps the playhead")
    E(pg, "window.E.seek(0)"); E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)"); pg.wait_for_timeout(300)
    hb = box(pg, ".m-head"); pg.mouse.move(hb["x"] + 1, hb["y"] + 40); pg.mouse.down(); pg.mouse.move(r["x"] + r["width"] - 8, hb["y"] + 40, steps=8); pg.wait_for_timeout(1000)
    check(tlleft() > 150 and E(pg, "window.E.t") > 15, "holding the playhead at the edge scrolls the timeline on and the playhead keeps going (%.1f s)" % E(pg, "window.E.t"))
    pg.mouse.up(); pg.wait_for_timeout(200)
    check(times() == t0, "none of these drags changes any shot")
    E(pg, "window.E.seek(0)"); E(pg, "(document.getElementById('m-tlscroll').scrollLeft = 0)"); pg.wait_for_timeout(300)

    # compact cards: picture on the left, text on the right
    mc = pg.locator(".mc"); a0, a1 = mc.nth(0).bounding_box(), mc.nth(1).bounding_box()
    check(mc.count() == 8 and abs(a0["y"] - a1["y"]) < 1 and a1["x"] > a0["x"] + a0["width"] - 1, "shot cards sit side by side in one row, %d cards" % mc.count())
    check(90 <= a0["height"] <= 160 and a0["height"] < sc_h * 0.2, "a card is short (%d px high, %.0f percent of the screen)" % (a0["height"], 100 * a0["height"] / sc_h))
    fr, bd = box(pg, card(1) + " .mc-frame"), box(pg, card(1) + " .mc-body")
    check(abs(fr["y"] - bd["y"]) < 2 and bd["x"] >= fr["x"] + fr["width"] - 1 and fr["width"] < a0["width"] * 0.5, "the picture is on the left and the text on the right")
    xs = [mc.nth(i).bounding_box() for i in range(mc.count())]
    check(sum(1 for q in xs if q["x"] < W - 40 and q["x"] + q["width"] > 40) >= 2, "two neighbouring cards are visible at the same time")
    txt = pg.inner_text(card(1) + " .mc-body")
    check("开场问候" in txt and "0.0–6.0 秒" in txt and "大家好" in txt, "a card shows title, time and subtitle")
    check(pg.locator(card(2) + " .sfx").count() >= 1 and "气流声" in pg.inner_text(card(2) + " .mc-body"), "a card shows its sound-effect buttons")
    check(pg.locator(".mc .notes, .mc .mc-comp, .mc .mc-toggle").count() == 0, "cards carry no notes or note box")
    shot(pg, "phone-edit-carousel")

    # browsing the cards does not move the timeline
    pg.click('.mblk[data-uid="3"]'); pg.wait_for_timeout(900)
    state = lambda: (E(pg, "window.E.t"), E(pg, "window.E.sel"), tlleft(), hl())
    s0, ll0 = state(), lleft()
    check(abs(s0[0] - 13) < 0.05 and s0[1] == 3 and s0[3] == "3" and ctr(card(3)) < 8, "clicking a timeline block locates that shot: playhead at 13 s, highlight and card on shot 3")
    touch("#m-list", 300, at=(300, box(pg, "#m-list")["y"] + 75))
    check(lleft() > ll0 + 100 and state() == s0, "a finger swipe browses the cards while the playhead, highlight and timeline stay where they were")
    shot(pg, "phone-edit-swiped-card")
    r = box(pg, "#m-list"); ll1 = lleft()
    mdrag(r["x"] + r["width"] - 30, r["y"] + 75, r["x"] + 30, r["y"] + 75)
    check(lleft() > ll1 + 100 and state() == s0, "dragging the card row with the mouse also browses without moving the timeline")
    c = min(range(mc.count()), key=lambda i: abs(mc.nth(i).bounding_box()["x"] + mc.nth(i).bounding_box()["width"] / 2 - W / 2))
    check(abs(mc.nth(c).bounding_box()["x"] + mc.nth(c).bounding_box()["width"] / 2 - W / 2) < 10 and not vis(pg, "#m-full"), "the dragged card row snaps to a card and does not open anything")
    mdrag(r["x"] + 30, r["y"] + 75, r["x"] + r["width"] - 30, r["y"] + 75)
    check(state() == s0, "dragging back changes nothing on the timeline either")

    check(E(pg, "JSON.stringify([...document.querySelectorAll('.mc')].map(c => (c.querySelector('.ub') || {}).textContent || ''))") == '["","","2","","1","","",""]', "phone cards show the same unread numbers as the desktop cards (shot 3: 2, shot 5: 1)")
    shot(pg, "phone-edit-unread")
    # tapping a card opens a full-screen page that grows out of the card
    pg.click('.mblk[data-uid="4"]'); pg.wait_for_timeout(900)
    cr = box(pg, card(4))
    pg.locator(card(4) + " .mc-sub").click(); pg.wait_for_timeout(110)
    clip = E(pg, "getComputedStyle(document.getElementById('m-full')).clipPath"); mid = box(pg, "#m-full")
    check(vis(pg, "#m-full") and clip.startswith("inset(") and "0px 0px 0px 0px" not in clip, "the page is growing out of the card while it opens (%s)" % clip[:60])
    shot(pg, "phone-edit-opening")
    pg.wait_for_timeout(700)
    full, scr = box(pg, "#m-full"), box(pg, "#m-edit")
    check(abs(full["x"] - scr["x"]) < 1 and abs(full["y"] - scr["y"]) < 1 and abs(full["width"] - scr["width"]) < 1 and abs(full["height"] - scr["height"]) < 1, "once open it covers the whole phone screen")
    check(E(pg, "document.elementFromPoint(%d, %d).closest('#m-full') !== null" % (W / 2, 400)) and E(pg, "document.elementFromPoint(%d, %d).closest('#m-full') !== null" % (W / 2, 800)), "nothing of the storyboard page is reachable behind it")
    x = box(pg, "#ms-close")
    check(pg.inner_text("#ms-close").strip() == "" and pg.locator("#ms-close svg").count() == 1 and "关闭" in pg.get_attribute("#ms-close", "aria-label") and x["x"] < scr["x"] + 80 and x["y"] < scr["y"] + 80, "a close button with only an icon sits at the top left")
    check(all(vis(pg, s) for s in ("#m-full .notes", "#m-full .mc-comp input", "#m-full .mc-send", "#m-full .ms-frame")) and "开场" not in pg.inner_text("#m-full .ms-top"), "the page shows the picture, notes and the note box, and no shot status buttons")
    shot(pg, "phone-edit-fullscreen")
    check(pg.locator("#m-full .mc-marks, #m-full [data-mark]").count() == 0 and "镜头状态" not in pg.inner_text("#m-full") and pg.locator(".mblk[class*=' m-']").count() == 0, "there is no shot status row in the page and no colour marks on the timeline")
    pg.locator("#m-full .mc-comp input").fill("这里的停顿再短一点"); pg.locator("#m-full .mc-send").click(); pg.wait_for_timeout(300)
    check("停顿再短一点" in E(pg, "JSON.stringify(window.E.notes[4])") and "停顿再短一点" in pg.inner_text("#m-full .notes") and vis(pg, "#m-full"), "writing and sending a note adds it to the shot and shows it in the page")
    shot(pg, "phone-edit-after-note")
    small = [s for s in ("#ms-close", "#m-full .mc-send", "#m-full .mc-comp input") for e in pg.locator(s).all() if e.is_visible() and e.bounding_box()["height"] < 40]
    check(not small, "close, status buttons, send and input are all comfortably tall (40 px or more)")
    pg.locator("#ms-close").click(); pg.wait_for_timeout(120)
    check(vis(pg, "#m-full"), "closing animates back instead of vanishing")
    pg.wait_for_timeout(600)
    check(not vis(pg, "#m-full") and vis(pg, "#m-list") and ctr(card(4)) < 8 and E(pg, "window.E.sel") == 4, "closing returns to the card row, staying on the same card")

    # the question to the user is answered inside the page
    pg.click('.mblk[data-uid="5"]'); pg.wait_for_timeout(900)
    pg.locator(card(5) + " .mc-frame").click(); pg.wait_for_timeout(800)
    pg.evaluate("() => { const b = document.querySelector('#m-full .ms-body'); b.scrollTop = b.scrollHeight; }"); pg.wait_for_timeout(300)
    check("需要你回答" in pg.inner_text("#m-full") and vis(pg, "#m-full .reply input"), "the question to the user and its answer box live in the full-screen page")
    shot(pg, "phone-edit-question")
    pg.locator("#m-full .reply input").fill("用 37%"); pg.locator("#m-full .reply button").click(); pg.wait_for_timeout(300)
    check("需要你回答" not in pg.inner_text("#m-full") and vis(pg, "#m-full"), "answering turns the note back to 待处理 and the page stays open")
    bs = lambda: E(pg, "document.querySelector('#m-full .ms-body').scrollTop")
    for n in range(3):
        pg.locator("#m-full .mc-comp input").fill("补充意见 %d：再看一遍这一段的节奏" % (n + 1)); pg.locator("#m-full .mc-send").click(); pg.wait_for_timeout(150)
    pg.evaluate("() => { document.querySelector('#m-full .ms-body').scrollTop = 0; }"); pg.wait_for_timeout(200)
    touch("#m-full .ms-body", 0, 160)
    check(bs() > 40, "a vertical finger swipe scrolls the page content")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(700)
    check(not vis(pg, "#m-full") and ctr(card(5)) < 8, "the card row comes back on the same card")
    check(pg.locator(card(5) + " .ub").count() == 0 and E(pg, "document.getElementById('m-full').parentNode.id") == "m-edit", "after viewing shot 5 its unread number is gone; the page is the same shared one, hosted inside the phone screen")

    pg.click("#m-vplay"); pg.wait_for_timeout(500)
    check(E(pg, "window.E.t") > 0 and E(pg, "document.documentElement.scrollHeight <= window.innerHeight + 1"), "play works and the phone page itself does not scroll")
    pg.click("#m-back"); pg.wait_for_timeout(800)
    check(vis(pg, "#m-home"), "back arrow returns to the phone home")
    b.close()
finish()
