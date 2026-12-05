"""Browser checks for the edit home page (index.html + home.js).

Usage: python .stride/toolbox/check_home.py carousel|search|all|transition
Builds a throwaway copy of the page with three fake edits (reusing the real sample edit's
frames) under .stride/toolbox/_tmp_home_check, drives it in headless Edge, then removes it.
Exit 0 on pass, 1 on fail.
"""
import pathlib, shutil, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
TMP = pathlib.Path(__file__).resolve().parent / "_tmp_home_check"
SAMPLE = ROOT / "edits" / "ai-talk-sample"
# Task 391 adds a fake login gate; seed a signed-in owner so these feature checks
# run on the home page itself. Harmless on the pre-391 page (key is ignored).
SEED = "localStorage.setItem('sb-session', JSON.stringify({role:'owner',name:'主人（你）'}));"
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def build():
    if TMP.exists():
        shutil.rmtree(TMP)
    (TMP / "edits").mkdir(parents=True, exist_ok=True)
    for f in list(ROOT.glob("*.html")) + list(ROOT.glob("*.css")) + list(ROOT.glob("*.js")):
        shutil.copy(f, TMP / f.name)
    shutil.copytree(ROOT / "sfx", TMP / "sfx")
    src = (SAMPLE / "edit.js").read_text(encoding="utf-8")
    spec = [("a", "AI 技术背景口播 · 样片", "规划中", "2026-12-02", src),
            ("b", "第二条口播 · 测试", "返工中", "2026-11-25", src.replace("技术背景", "产品思路")),
            ("c", "第三条口播 · 测试", "已通过", "2026-01-05", src.replace("AI", "剪辑"))]
    rows = []
    for i, title, status, date, text in spec:
        d = TMP / "edits" / i
        shutil.copytree(SAMPLE / "frames", d / "frames")
        (d / "edit.js").write_text(text.replace("AI 技术背景口播 · 样片", title), encoding="utf-8")
        rows.append("{id:'%s',title:'%s',status:'%s',created:'%s',updated:'%s'}" % (i, title, status, date, date))
    (TMP / "edits" / "index.js").write_text("window.EDITS=[" + ",".join(rows) + "];", encoding="utf-8")


def visible(pg):
    return pg.locator(".cv:not(.gone)").count()


def carousel(pg, url):
    pg.goto(url); pg.wait_for_timeout(1200)
    check(visible(pg) == 3, "carousel shows all 3 edits")
    txt = pg.inner_text("#stage")
    check("1 分 1 秒" in txt and "6 镜" in txt and "规划中" in txt, "card shows duration, shot count and status")
    check(pg.inner_text("#count") == "1 / 3", "counter starts at 1 / 3")
    pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(700)
    check(pg.inner_text("#count") == "2 / 3", "arrow key moves to next")
    pg.click("#prev"); pg.wait_for_timeout(500)
    check(pg.inner_text("#count") == "1 / 3", "prev button moves back")
    box = pg.locator("#stage").bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2 + 300, box["y"] + 200)
    pg.mouse.down(); pg.mouse.move(box["x"] + box["width"] / 2 - 100, box["y"] + 200, steps=6); pg.mouse.up()
    pg.wait_for_timeout(600)
    check(pg.inner_text("#count") == "2 / 3", "dragging left moves to next")
    pg.click("#prev"); pg.wait_for_timeout(500)
    pg.locator(".cv.cur").click(); pg.wait_for_timeout(1500)
    check("edit.html?edit=a" in pg.url, "clicking the centre card opens its storyboard page")
    check(pg.locator(".shot").count() == 6, "storyboard page still shows all 6 shot cards")
    pg.click("#back"); pg.wait_for_timeout(1500)
    check(pg.url.endswith("index.html"), "back link returns to the home page")


def search(pg, url):
    pg.goto(url); pg.wait_for_timeout(1200)
    pg.fill("#q", "产品思路"); pg.wait_for_timeout(800)
    check(visible(pg) == 1 and pg.inner_text("#count") == "1 / 1", "script-text search leaves only the matching edit")
    pg.fill("#q", "没有太大关系"); pg.wait_for_timeout(800)
    check(visible(pg) == 3, "a sentence all three edits contain keeps all three")
    pg.fill("#q", "第二条"); pg.wait_for_timeout(800)
    check(visible(pg) == 1, "name search leaves only the matching edit")
    pg.fill("#q", "不存在的词xyz"); pg.wait_for_timeout(800)
    check(visible(pg) == 0 and pg.locator("#empty.hide").count() == 0, "no match shows the empty message")
    pg.fill("#q", "第二条"); pg.wait_for_timeout(500)
    check(pg.locator("#chips .chip").count() == 1, "search shows one removable tag")
    pg.click("#chips .chip"); pg.wait_for_timeout(800)
    check(visible(pg) == 3 and pg.input_value("#q") == "", "clicking the tag clears the search")


def view_all(pg, url):
    pg.goto(url); pg.wait_for_timeout(1200)
    pg.click("#open-all"); pg.wait_for_timeout(900)
    check(pg.locator(".tile").count() == 3, "wall shows 3 tiles")
    pg.click("#st-btns button[data-s='返工中']"); pg.wait_for_timeout(500)
    check(pg.locator(".tile").count() == 1, "status filter keeps one edit")
    pg.click("#st-btns button[data-s='']"); pg.wait_for_timeout(300)
    pg.select_option("#date", "custom"); pg.fill("#d-from", "2026-11-01"); pg.fill("#d-to", "2026-12-31"); pg.wait_for_timeout(500)
    check(pg.locator(".tile").count() == 2, "custom date range keeps the two edits inside it")
    pg.select_option("#date", "all"); pg.wait_for_timeout(300)
    pg.click("#lay-date"); pg.wait_for_timeout(700)
    check(pg.locator(".grp").count() >= 2, "date grouping shows several groups")
    pg.click("#lay-wall"); pg.fill("#q", "有技术背景"); pg.wait_for_timeout(700)
    check("<mark>" in pg.inner_html("#results"), "matched words are highlighted")
    pg.fill("#q", "")
    tile = pg.locator(".tile").first
    before = tile.locator(".cover").evaluate("e => e.style.backgroundImage")
    tile.hover(); pg.wait_for_timeout(1700)
    after = tile.locator(".cover").evaluate("e => e.style.backgroundImage")
    check(before != after, "hovering a tile cycles its frames")
    pg.fill("#q", "第二条"); pg.click("#back-home"); pg.wait_for_timeout(900)
    check(visible(pg) == 1 and pg.locator("#chips .chip").count() == 1, "filter is kept when going back to the carousel")


def page(b, **kw):
    ctx = b.new_context(**kw)
    ctx.add_init_script(SEED)
    return ctx.new_page()


def transition(b, url):
    pg = page(b, viewport={"width": 1280, "height": 800})
    pg.goto(url); pg.wait_for_timeout(1200)
    pg.click("#open-all"); pg.wait_for_timeout(120)
    op = float(pg.evaluate("getComputedStyle(document.getElementById('home')).opacity"))
    check(0 < op < 1, "home fades out gradually (opacity %.2f mid-way)" % op)
    pg.wait_for_timeout(700)
    pg.click("#back-home"); pg.wait_for_timeout(1000)
    pg.locator(".cv.cur").click(); pg.wait_for_timeout(120)
    check(pg.evaluate("document.body.classList.contains('leave')"), "home slides out before opening an edit")
    pg.wait_for_timeout(500)
    pg.wait_for_function("location.href.includes('edit.html')")
    pg.wait_for_timeout(80)
    # pre-391 edit page animates body > header; the 391 layout animates #edit itself
    op = float(pg.evaluate("getComputedStyle(document.querySelector('body > header') || document.getElementById('edit')).opacity"))
    check(op < 1, "edit page slides in (opacity %.2f just after load)" % op)
    pg.close()
    rm = page(b, reduced_motion="reduce", viewport={"width": 1280, "height": 800})
    rm.goto(url); rm.wait_for_timeout(1000)
    rm.click("#open-all"); rm.wait_for_timeout(120)
    op = float(rm.evaluate("getComputedStyle(document.getElementById('home')).opacity"))
    check(op == 0, "reduced motion: switch is instant (opacity %.2f)" % op)


def main():
    group = sys.argv[1] if len(sys.argv) > 1 else "carousel"
    if not (SAMPLE / "edit.js").exists():
        print("FAIL sample edit missing: edits/ai-talk-sample/edit.js"); return 1
    errs = []
    try:
        build()
        url = (TMP / "index.html").as_uri()
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge")
            if group == "transition":
                transition(b, url)
            else:
                pg = page(b, viewport={"width": 1280, "height": 800})
                pg.on("pageerror", lambda e: errs.append(str(e)))
                {"carousel": carousel, "search": search, "all": view_all}[group](pg, url)
            b.close()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    check(not errs, "no page errors %s" % errs)
    return 1 if fails else 0


sys.exit(main())
