"""Browser checks for the task-391 UI restore (index.html + edit.html, fake data).

Usage: python .stride/toolbox/check_ui.py load|auth|manage|review|shots|notes|phone|regress
Builds a throwaway copy of the pages with three fake edits (reusing the real sample
edit's frames) under .stride/toolbox/_tmp_ui_check, drives it in headless Edge, then
removes it. Exit 0 on pass, 1 on fail.

Objective checks only: elements exist, respond to clicks with fake data, management
controls hide at phone width, old features still work. Visual agreement with the
accepted prototype (.stride/383/prototype/) is judged by the user, not here.
"""
import pathlib, shutil, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
TMP = pathlib.Path(__file__).resolve().parent / "_tmp_ui_check"
SAMPLE = ROOT / "edits" / "ai-talk-sample"
SEED = "localStorage.setItem('sb-session', JSON.stringify({role:'owner',name:'主人（你）'}));"
SPY = ("window.__plays=[];(function(){var p=HTMLMediaElement.prototype.play;"
       "HTMLMediaElement.prototype.play=function(){try{window.__plays.push(this.currentSrc||this.src||'')}catch(e){}"
       "return p.apply(this,arguments).catch(function(){})}})();")
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def build():
    if TMP.exists():
        shutil.rmtree(TMP)
    (TMP / "edits").mkdir(parents=True, exist_ok=True)
    for f in ROOT.glob("*.html"):
        shutil.copy(f, TMP / f.name)
    for pat in ("*.css", "*.js"):
        for f in ROOT.glob(pat):
            shutil.copy(f, TMP / f.name)
    shutil.copytree(ROOT / "sfx", TMP / "sfx")
    src = (SAMPLE / "edit.js").read_text(encoding="utf-8")
    spec = [("a", "AI 技术背景口播 · 样片", "待审阅", "2026-12-02", src),
            ("b", "第二条口播 · 测试", "返工中", "2026-11-25", src.replace("技术背景", "产品思路")),
            ("c", "第三条口播 · 测试", "规划中", "2026-01-05", src.replace("AI", "剪辑"))]
    rows = []
    for i, title, status, date, text in spec:
        d = TMP / "edits" / i
        shutil.copytree(SAMPLE / "frames", d / "frames")
        (d / "edit.js").write_text(text.replace("AI 技术背景口播 · 样片", title), encoding="utf-8")
        rows.append("{id:'%s',title:'%s',status:'%s',created:'%s',updated:'%s'}" % (i, title, status, date, date))
    (TMP / "edits" / "index.js").write_text("window.EDITS=[" + ",".join(rows) + "];", encoding="utf-8")


def page(b, errs, seed=True, **kw):
    ctx = b.new_context(**kw)
    ctx.add_init_script(SPY + (SEED if seed else ""))
    pg = ctx.new_page()
    pg.set_default_timeout(8000)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return pg


def url(name="index.html"):
    return (TMP / name).as_uri()


def load(b, errs):
    pg = page(b, errs, viewport={"width": 1280, "height": 800})
    pg.goto(url()); pg.wait_for_timeout(1200)
    check(pg.locator("#home").is_visible(), "desktop: home visible after seeded sign-in")
    check(pg.locator(".cv:not(.gone)").count() == 3, "desktop: carousel shows 3 edits")
    check(pg.locator(".cv .pic.has").evaluate_all(
        "pics => pics.length === 3 && pics.every(pic => getComputedStyle(pic).backgroundSize === 'cover' && getComputedStyle(pic).backgroundPosition === '50% 50%')"),
        "desktop: loaded thumbnails show each full cover in its own aspect-ratio box")
    check(pg.locator("#avatar").is_visible() and pg.locator("#new-edit").is_visible(), "desktop: avatar and plus button present")
    pg.click('[data-width="phone"]'); pg.wait_for_timeout(700)
    check(pg.evaluate("document.getElementById('app').clientWidth") == 390, "phone preview: fixed 390px screen frame")
    check(pg.locator("#m-home").is_visible(), "phone preview: portrait home shown")
    pg.locator(".m-card.cur").click()
    pg.wait_for_url("**/edit.html?edit=a")
    check(pg.locator("#m-edit").is_visible() and pg.locator("#statusbar").is_visible(),
          "phone preview: opening an edit keeps the same simulated phone frame")
    pg.click("#m-back")
    pg.wait_for_url("**/index.html")
    check(pg.locator("#m-home").is_visible() and pg.locator("#statusbar").is_visible(),
          "phone preview: returning home keeps the same simulated phone frame")
    pg.click('[data-width="auto"]'); pg.wait_for_timeout(400)
    pg.goto(url("edit.html") + "?edit=a"); pg.wait_for_timeout(1200)
    check(pg.locator("#edit").is_visible() and pg.locator(".shot").count() == 6, "edit page: 6 shot cards")
    check(pg.locator("#v").is_visible(), "edit page: real video element present")
    check(pg.evaluate("document.body.scrollHeight <= innerHeight + 1"), "layout contract: page itself does not scroll")
    check(pg.evaluate("getComputedStyle(document.getElementById('shots')).overflowY") == "auto", "layout contract: only the shot list scrolls")
    check(pg.locator(".tl").is_visible(), "layout contract: timeline stays fixed on screen")
    m = page(b, errs, viewport={"width": 390, "height": 844})
    m.goto(url()); m.wait_for_timeout(1200)
    check(m.locator("#m-home").is_visible() and not m.locator("#home").is_visible(), "narrow window: portrait home, desktop home hidden")
    m.goto(url("edit.html") + "?edit=a"); m.wait_for_timeout(1200)
    check(m.locator("#m-edit").is_visible() and not m.locator("#edit").is_visible(), "narrow window: portrait edit page")
    card_list = m.locator("#m-list").bounding_box()
    check(card_list is not None and card_list["y"] + card_list["height"] <= 844,
          "narrow window: the full shot card strip fits below the timeline")
    check(m.evaluate("document.body.scrollHeight <= innerHeight + 1"), "narrow window: page itself does not scroll")


def auth(b, errs):
    pg = page(b, errs, seed=False, viewport={"width": 1280, "height": 800})
    pg.goto(url()); pg.wait_for_timeout(1000)
    check(pg.locator("#auth").is_visible() and pg.locator("#login-form").is_visible(), "first visit: login page shown")
    for l in ("2", "3", "1"):
        pg.click('#lsw [data-l="%s"]' % l); pg.wait_for_timeout(300)
        check(pg.get_attribute("#auth", "data-layout") == l, "login layout %s switchable" % l)
    pg.fill("#lg-user", ""); pg.fill("#lg-pass", ""); pg.click('#login-form button[type="submit"]'); pg.wait_for_timeout(300)
    check(pg.inner_text("#lg-err").strip() != "", "empty account/password shows an error")
    pg.fill("#lg-user", "owner"); pg.fill("#lg-pass", "123456"); pg.click('#login-form button[type="submit"]'); pg.wait_for_timeout(1100)
    check(pg.locator("#home").is_visible() and pg.locator("#avatar").is_visible(), "sign-in: login box gives way to home with avatar")
    check(pg.evaluate("JSON.parse(localStorage.getItem('sb-session')).role") == "owner", "sign-in: fake session kept as owner")
    pg.click("#avatar"); pg.wait_for_timeout(300)
    check(pg.locator("#menu").is_visible(), "avatar opens the account menu")
    pg.click("#mk-invite"); pg.wait_for_timeout(300)
    check(pg.locator("#invite").is_visible() and "/invite/" in pg.inner_text("#inv-link"), "invite link generated and shown")
    pg.click("#inv-copy"); pg.wait_for_timeout(300)
    check(pg.locator("#toast.show").count() == 1, "copying the invite link shows a toast")
    pg.click("#inv-open"); pg.wait_for_timeout(500)
    check(pg.locator("#setpw-form").is_visible(), "opening the invite link shows the set-password page")
    pg.click('#setpw-form button[type="submit"]'); pg.wait_for_timeout(200)
    check(pg.inner_text("#pw-err").strip() != "", "set-password: missing name rejected")
    pg.fill("#pw-name", "阿青"); pg.fill("#pw-1", "short"); pg.fill("#pw-2", "short")
    pg.click('#setpw-form button[type="submit"]'); pg.wait_for_timeout(200)
    check("8" in pg.inner_text("#pw-err"), "set-password: short password rejected")
    pg.fill("#pw-1", "Abcd1234!"); pg.fill("#pw-2", "Abcd1234?")
    pg.click('#setpw-form button[type="submit"]'); pg.wait_for_timeout(200)
    check(pg.inner_text("#pw-err").strip() != "", "set-password: mismatch rejected")
    pg.fill("#pw-2", "Abcd1234!"); pg.wait_for_timeout(200)
    check("l4" in (pg.get_attribute("#pw-meter", "class") or ""), "password strength meter reacts")
    pg.click('#setpw-form button[type="submit"]'); pg.wait_for_timeout(1100)
    check(pg.locator("#home").is_visible(), "set-password: invited person lands on home")
    check(pg.evaluate("JSON.parse(localStorage.getItem('sb-session')).role") == "invited", "set-password: session is invited")
    check(not pg.locator("#new-edit").is_visible() and pg.locator(".gear:visible").count() == 0, "invited: no plus button, no card settings")
    pg.click("#avatar"); pg.click("#logout"); pg.wait_for_timeout(600)
    check(pg.locator("#login-form").is_visible(), "logout returns to the login page")
    m = page(b, errs, seed=False, viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    m.goto(url())
    m.click("#proto-t")
    m.click("#go-setpw")
    m.click("#proto-t")
    for layout in ("1", "2", "3"):
        m.click(f'.m-lsw [data-l="{layout}"]')
        card = m.locator("#m-card").bounding_box()
        check(card is not None and card["x"] >= 0 and card["x"] + card["width"] <= 390,
              f"phone set-password layout {layout} stays fully within the screen")


def manage(b, errs):
    pg = page(b, errs, viewport={"width": 1280, "height": 800})
    pg.goto(url()); pg.wait_for_timeout(1200)
    pg.click("#new-edit"); pg.wait_for_timeout(300)
    check(pg.locator("#mask").is_visible() and "新" in pg.inner_text("#dlg-t"), "plus opens the name-only dialog")
    pg.fill("#dlg-in", "测试新剪辑"); pg.click('#dlg button[type="submit"]'); pg.wait_for_timeout(700)
    check(pg.inner_text("#count") == "1 / 4" and pg.locator(".cv:not(.gone)").count() == 3,
          "new edit enters the four-item carousel; only the two nearest neighbours are rendered beside it")
    check(pg.inner_text(".cv.cur h3") == "测试新剪辑" and "规划中" in pg.inner_text(".cv.cur"), "new edit is current, status 规划中")
    pg.locator(".cv.cur").click()
    pg.wait_for_selector("#shot1")
    check(pg.inner_text("#ed-title") == "测试新剪辑" and pg.locator(".shot").count() == 1
          and "等智能体补上" in pg.inner_text("#shot1"), "new edit opens its own planning storyboard")
    pg.go_back()
    pg.wait_for_selector(".cv.cur .gear")
    pg.click(".cv.cur .gear"); pg.wait_for_timeout(300)
    check(pg.locator("#cmenu").is_visible() and pg.locator("#cmenu button").count() == 3, "gear opens rename/pin/archive menu")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    check(not pg.locator("#cmenu").is_visible(), "Escape closes the menu")
    pg.click(".cv.cur", button="right"); pg.wait_for_timeout(300)
    check(pg.locator("#cmenu").is_visible(), "right-click opens the same menu")
    pg.click('#cmenu [data-act="rename"]'); pg.wait_for_timeout(300)
    pg.fill("#dlg-in", "改过的名字"); pg.click('#dlg button[type="submit"]'); pg.wait_for_timeout(600)
    check(pg.inner_text(".cv.cur h3") == "改过的名字", "rename updates the card title")
    pg.click(".cv.cur .gear"); pg.click('#cmenu [data-act="archive"]'); pg.wait_for_timeout(600)
    check(pg.locator(".cv:not(.gone)").count() == 3, "archive removes the edit from the carousel")
    pg.click("#open-all"); pg.wait_for_timeout(700)
    check("改过的名字" not in pg.inner_text("#results"), "archived edit hidden from view-all too")
    pg.click("#back-home"); pg.wait_for_timeout(700)
    pg.click("#next"); pg.wait_for_timeout(600)
    pinned_title = pg.inner_text(".cv.cur h3")
    pg.click(".cv.cur .gear"); pg.click('#cmenu [data-act="pin"]'); pg.wait_for_timeout(600)
    check(pg.inner_text(".cv.cur h3") == pinned_title and pg.inner_text("#count") == "1 / 3", "pin moves the edit to the front")
    check(pg.locator(".cv.cur .tag", has_text="置顶").count() == 1, "pinned card carries the 置顶 tag")
    pg.click(".cv.cur .gear"); pg.wait_for_timeout(200)
    check(pg.inner_text('#cmenu [data-act="pin"]') == "取消置顶", "menu offers unpin for a pinned edit")
    pg.click('#cmenu [data-act="pin"]'); pg.wait_for_timeout(500)


def review(b, errs):
    pg = page(b, errs, viewport={"width": 1280, "height": 800})
    pg.goto(url("edit.html") + "?edit=a"); pg.wait_for_timeout(1200)
    check(pg.inner_text("#ed-status") == "待审阅", "review bar: status chip shows 待审阅")
    check(pg.locator("#rb-ok").is_visible() and pg.locator("#rb-no").is_visible(), "待审阅 shows 通过 and 要求修改")
    pg.click("#rb-no"); pg.wait_for_timeout(300)
    check(pg.locator("#rb-why").is_visible() and pg.locator("#rb-send").is_visible(), "要求修改 asks for an optional reason")
    pg.fill("#rb-why", "节奏再快一点"); pg.click("#rb-send"); pg.wait_for_timeout(400)
    check(pg.inner_text("#ed-status") == "返工中" and pg.locator("#rbar.quiet").count() == 1, "asking for changes sets 返工中, bar goes quiet")
    pg.click("#back"); pg.wait_for_timeout(1500)
    check("返工中" in pg.inner_text(".cv.cur"), "home card reflects the new status")
    pg.goto(url("edit.html") + "?edit=a"); pg.wait_for_timeout(1200)
    check(pg.locator("#rb-ok").count() == 0, "返工中: no review buttons until resubmit")
    pg.click("#demo-resubmit"); pg.wait_for_timeout(400)
    check(pg.inner_text("#ed-status") == "待审阅" and pg.locator("#rb-ok").is_visible(), "resubmit brings back 待审阅 and the buttons")
    pg.click("#rb-ok"); pg.wait_for_timeout(400)
    check(pg.inner_text("#ed-status") == "已通过", "approve sets 已通过")
    pg.click('[data-role="invited"]'); pg.wait_for_timeout(400)
    check(not pg.locator("#rbar").is_visible(), "invited role does not see the review bar")


def shots(b, errs):
    pg = page(b, errs, viewport={"width": 1280, "height": 800})
    pg.goto(url("edit.html") + "?edit=a"); pg.wait_for_timeout(1200)
    check(pg.locator(".shot").count() == 6, "six shot cards")
    check(pg.locator('#shot1 input[data-f="s"]').is_disabled(), "first shot's start is fixed")
    e1 = pg.locator('#shot1 input[data-f="e"]')
    check(e1.input_value() == "6.0", "shot 1 end starts at 6.0")
    e1.fill("7.5"); e1.dispatch_event("change"); pg.wait_for_timeout(500)
    check(pg.locator('#shot2 input[data-f="s"]').input_value() == "7.5", "changing shot 1 end moves shot 2 start")
    check(pg.locator("#undo").is_enabled(), "undo becomes available after a change")
    check("已自动保存" in pg.inner_text("#saved"), "save hint says the change is kept")
    pg.click("#undo"); pg.wait_for_timeout(500)
    check(pg.locator('#shot1 input[data-f="e"]').input_value() == "6.0" and pg.locator('#shot2 input[data-f="s"]').input_value() == "6.3", "undo restores both boundaries")
    check(pg.locator("#undo").is_disabled(), "undo disabled again with empty stack")
    bad = pg.locator('#shot1 input[data-f="e"]')
    bad.fill("50"); bad.dispatch_event("change"); pg.wait_for_timeout(300)
    check(pg.locator("#toast.show").count() == 1, "overlapping change shows a refusal toast")
    pg.wait_for_timeout(900)
    check(pg.locator('#shot1 input[data-f="e"]').input_value() == "6.0", "refused value snaps back")
    e1 = pg.locator('#shot1 input[data-f="e"]')
    e1.fill("7.5"); e1.dispatch_event("change"); pg.wait_for_timeout(400)
    pg.keyboard.press("Control+z"); pg.wait_for_timeout(400)
    check(pg.locator('#shot1 input[data-f="e"]').input_value() == "6.0", "Ctrl+Z undoes the last change")


def notes(b, errs):
    pg = page(b, errs, viewport={"width": 1280, "height": 800})
    pg.goto(url("edit.html") + "?edit=a"); pg.wait_for_timeout(1200)
    check(pg.inner_text("#shot3 .ub") == "2" and pg.inner_text("#shot5 .ub") == "1", "cards show unread note counts")
    check(pg.locator("#shot2 .ub").count() == 0, "read notes show no badge")
    pg.click("#shot3 h2"); pg.wait_for_timeout(700)
    check(pg.locator("#m-full").is_visible(), "clicking a card opens the full-page notes sheet")
    box, app = pg.locator("#m-full").bounding_box(), pg.locator("#app").bounding_box()
    check(box["width"] >= app["width"] - 2 and box["height"] >= app["height"] - 2, "sheet covers the whole page")
    check(pg.locator("#m-full .note").count() == 2, "sheet lists all notes of the shot")
    check(pg.locator("#shot3 .ub").count() == 0, "opening clears the unread badge")
    pg.fill(".mc-comp input", "这里改一下"); pg.click(".mc-send"); pg.wait_for_timeout(500)
    check(pg.locator("#m-full .note").count() == 3 and "这里改一下" in pg.inner_text("#m-full .notes"), "sending adds the note")
    check("待处理" in pg.inner_text("#m-full .note:last-child .ns"), "sent note starts as 待处理")
    pg.click("#ms-close"); pg.wait_for_timeout(600)
    check(not pg.locator("#m-full").is_visible(), "close returns to the cards")
    pg.click("#shot5 h2"); pg.wait_for_timeout(700)
    check(pg.locator("#m-full .reply").is_visible(), "needs-answer note shows the reply box")
    pg.fill(".reply input", "用 37%"); pg.click(".reply button"); pg.wait_for_timeout(500)
    check("用 37%" in pg.inner_text("#m-full .notes") and "待处理" in pg.inner_text("#m-full .note .ns"), "answering turns the note back to 待处理")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(600)
    check(not pg.locator("#m-full").is_visible(), "Escape closes the sheet")


def phone(b, errs):
    pg = page(b, errs, viewport={"width": 390, "height": 844})
    pg.goto(url()); pg.wait_for_timeout(1200)
    check(pg.locator("#m-chips button").count() == 5, "portrait home keeps the status filter chips")
    check(pg.locator("#m-q").is_visible(), "portrait home keeps the bottom search box")
    check(not pg.locator("#new-edit").is_visible() and pg.locator(".gear:visible").count() == 0, "portrait home: no create or card settings")
    pg.fill("#m-q", "第二条"); pg.wait_for_timeout(600)
    check(pg.locator(".m-card").count() == 1, "portrait search narrows the carousel")
    pg.fill("#m-q", ""); pg.wait_for_timeout(400)
    pg.click('#m-chips button:has-text("待审阅")'); pg.wait_for_timeout(600)
    check(pg.locator(".m-card").count() == 1, "status chip filters the carousel")
    pg.click('#m-chips button:has-text("全部")'); pg.wait_for_timeout(600)
    pg.click("#m-avatar"); pg.wait_for_timeout(400)
    check(pg.locator("#m-menu").is_visible(), "portrait avatar opens the account sheet")
    pg.click("#m-menu-x"); pg.wait_for_timeout(300)
    pg.click(".m-card.cur"); pg.wait_for_timeout(1200)
    check(pg.locator("#m-edit").is_visible(), "portrait edit page opens")
    vid = pg.locator(".m-vid").bounding_box()
    check(vid["height"] > 844 * 0.5, "video area takes more than half the screen")
    check(pg.locator(".mtk").count() == 6, "timeline keeps five tracks plus ruler")
    check(pg.locator(".mtk.cd .mblk.card").count() == 4, "the card track shows all four card cues")
    check(pg.locator(".mc-body .mc-sfx + .mc-sub").count() > 0, "card sound buttons are above the subtitle as in the prototype")
    check(pg.locator(".mc").count() == 6, "six horizontal shot cards")
    check(pg.evaluate("var l=document.getElementById('m-list'); l.scrollWidth > l.clientWidth"), "shot cards swipe horizontally")
    before_tl = pg.evaluate("document.getElementById('m-tlscroll').scrollLeft")
    box = pg.locator("#m-list").bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.mouse.down(); pg.mouse.move(box["x"] + box["width"] / 2 - 200, box["y"] + box["height"] / 2, steps=6); pg.mouse.up()
    pg.wait_for_timeout(700)
    check(pg.evaluate("document.getElementById('m-list').scrollLeft") > 0, "swiping browses the cards")
    check(pg.evaluate("document.getElementById('m-tlscroll').scrollLeft") == before_tl, "swiping cards does not move the timeline")
    check(pg.locator(".time input:visible").count() == 0 and not pg.locator("#undo").is_visible() and not pg.locator("#rbar").is_visible(), "portrait: no boundary inputs, undo or review bar")
    pg.click(".mc-sfx .sfx >> visible=true >> nth=0"); pg.wait_for_timeout(400)
    check(any("sfx/" in s for s in pg.evaluate("window.__plays")), "sound buttons audition on the phone")
    pg.click(".mc.sel .mc-frame"); pg.wait_for_timeout(700)
    check(pg.locator("#m-full").is_visible(), "tapping a card opens the full-page sheet")
    pg.fill(".mc-comp input", "手机上写的意见"); pg.click(".mc-send"); pg.wait_for_timeout(500)
    check("手机上写的意见" in pg.inner_text("#m-full .notes"), "writing and sending a note works on the phone")
    pg.click("#ms-close"); pg.wait_for_timeout(600)
    tl = pg.locator("#m-tlscroll").bounding_box()
    inner = pg.locator("#m-tlin").bounding_box()
    cx = tl["x"] + tl["width"] * 0.5
    pg.mouse.click(cx, tl["y"] + 7); pg.wait_for_timeout(500)
    t = pg.evaluate("document.getElementById('v').currentTime")
    expect = (cx - inner["x"]) / inner["width"] * 61.06
    check(abs(t - expect) < 1.5, "tapping the timeline seeks the video")


def regress(b, errs):
    pg = page(b, errs, viewport={"width": 1280, "height": 800})
    pg.goto(url("edit.html") + "?edit=a"); pg.wait_for_timeout(1500)
    ruler = pg.locator("#ruler").bounding_box()
    timeline = pg.locator("#tlscroll").bounding_box()
    click_x = timeline["x"] + timeline["width"] / 2
    pg.mouse.click(click_x, ruler["y"] + ruler["height"] / 2); pg.wait_for_timeout(500)
    expected = (click_x - ruler["x"]) / ruler["width"] * 61.06
    check(abs(pg.evaluate("document.getElementById('v').currentTime") - expected) < 1.5, "clicking the timeline seeks the video")
    n0 = len(pg.evaluate("window.__plays"))
    pg.click(".shot .sfx >> nth=0"); pg.wait_for_timeout(300)
    pg.click("#t-sfx .mk >> nth=0"); pg.wait_for_timeout(300)
    plays = pg.evaluate("window.__plays")
    check(len(plays) >= n0 + 2 and all("sfx/" in s for s in plays[n0:]), "card and timeline sound buttons play the real sound files")
    pg.click("#t-shots .blk >> nth=4"); pg.wait_for_timeout(900)
    check(pg.evaluate("document.getElementById('shots').scrollTop") > 0, "follow-scroll moves the list to the current shot")
    check(pg.locator(".shot.on").get_attribute("id") == "shot5", "current shot card highlighted")
    top = pg.evaluate("document.getElementById('shots').scrollTop")
    pg.uncheck("#follow"); pg.click("#t-shots .blk >> nth=5"); pg.wait_for_timeout(900)
    check(abs(pg.evaluate("document.getElementById('shots').scrollTop") - top) < 3, "follow off: list stays put")
    pg.check("#follow")
    img = pg.locator(".frames img >> nth=0")
    img.click(); pg.wait_for_timeout(400)
    check(abs(pg.evaluate("document.getElementById('v').currentTime") - float(img.get_attribute("data-t"))) < 0.6, "clicking a frame seeks to its time")
    t0 = pg.evaluate("document.getElementById('v').currentTime")
    pg.click("#vplay"); pg.wait_for_timeout(700)
    check(not pg.evaluate("document.getElementById('v').paused"), "play button starts the video")
    check(pg.evaluate("document.getElementById('v').currentTime") > t0, "time readout advances with playback")
    pg.click("#vplay"); pg.wait_for_timeout(300)
    check(pg.evaluate("document.getElementById('v').paused"), "play button pauses the video")


def main():
    group = sys.argv[1] if len(sys.argv) > 1 else "load"
    groups = {"load": load, "auth": auth, "manage": manage, "review": review,
              "shots": shots, "notes": notes, "phone": phone, "regress": regress}
    if group not in groups:
        print("FAIL unknown group: " + group); return 1
    if not (SAMPLE / "edit.js").exists():
        print("FAIL sample edit missing: edits/ai-talk-sample/edit.js"); return 1
    errs = []
    try:
        build()
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge")
            groups[group](b, errs)
            b.close()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    check(not errs, "no page errors %s" % errs)
    return 1 if fails else 0


sys.exit(main())
