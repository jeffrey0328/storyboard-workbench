"""Task 383: each sample edit has its own picture ratio (9:16, 16:9, 1:1, 4:5, 3:4): home cards (desktop and phone), search, and the storyboard video area."""
import sys
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *

E = lambda pg, js: pg.evaluate("() => " + js)
RATIOS = {"16:9": 16 / 9, "9:16": 9 / 16, "1:1": 1, "4:5": 4 / 5, "3:4": 3 / 4}
size = lambda pg, sel: E(pg, "(() => { const e = document.querySelector('%s'); return [e.offsetWidth, e.offsetHeight]; })()" % sel)


def pics(pg, card, pic, every=False):
    """(ratio label shown on the card, picture w/h, card w, card h) for every visible card."""
    return E(pg, """(() => [...document.querySelectorAll('%s')].filter(c => %s || (!c.classList.contains('gone') && getComputedStyle(c).opacity !== '0')).map(c => {
      const p = c.querySelector('%s'); return [c.querySelector('.tag.gray').textContent, p.offsetWidth / p.offsetHeight, c.offsetWidth, c.offsetHeight]; }))()""" % (card, "true" if every else "false", pic))


def home_check(pg, card, pic, label):
    rows = pics(pg, card, pic, True)
    check(len({r[0] for r in rows}) == 5 and {r[0] for r in rows} >= {"16:9", "9:16", "1:1"}, "%s: the home cards show at least five different ratios including 9:16, 16:9 and 1:1 (%s)" % (label, ", ".join(r[0] for r in rows)))
    check(all(abs(r[1] - RATIOS[r[0]]) < 0.03 for r in rows), "%s: every cover is drawn in its own ratio, not cropped to one shape" % label)
    check(len({(r[2], r[3]) for r in rows}) == 1, "%s: all cards keep the same size, so the carousel stays even whatever the ratio" % label)


with sync_playwright() as p:
    b, pg = open_page(p, 1280, 800)
    login(pg)
    check(E(pg, "window.PROTO.edits.filter(e => !e.archived).map(e => e.ratio).join(',')") == "16:9,9:16,1:1,4:5,3:4", "sample data: five edits with 16:9, 9:16, 1:1, 4:5 and 3:4")
    for _ in range(1):
        pg.wait_for_timeout(300)
    home_check(pg, ".cv", ".pic", "desktop"); shot(pg, "ratio-home-desktop")
    pg.fill("#q", "旅行"); pg.wait_for_timeout(700)
    r = pics(pg, ".cv", ".pic")
    check(len(r) == 1 and r[0][0] == "1:1" and abs(r[0][1] - 1) < 0.03, "desktop: after searching, the one card left is still drawn square")
    shot(pg, "ratio-home-search-desktop")
    pg.fill("#q", "课程"); pg.wait_for_timeout(700)
    r = pics(pg, ".cv", ".pic")
    check(len(r) == 1 and r[0][0] == "3:4" and abs(r[0][1] - 0.75) < 0.03, "desktop: searching 课程 leaves the 3:4 card drawn in 3:4")
    pg.fill("#q", "产品发布"); pg.wait_for_timeout(700)
    pg.click("#acts button:has-text('打开')"); pg.wait_for_timeout(900)
    vw, vh = size(pg, "#vid"); pl = pg.locator(".player").bounding_box()
    check(abs(vw / vh - 9 / 16) < 0.02 and vh <= pl["height"] + 1 and vw <= pl["width"] + 1, "desktop: the 9:16 edit shows a tall video area (%d x %d), not stretched" % (vw, vh))
    shot(pg, "ratio-edit-portrait-desktop")
    pg.mouse.move(100, 540); pg.wait_for_timeout(900)
    check(abs(pg.locator(".player").bounding_box()["width"] - 320) < 2, "desktop: on the tall video the video column does not widen (widening would not make the picture any bigger)")
    pg.mouse.move(1000, 540); pg.wait_for_timeout(500)
    pg.click("#back"); pg.wait_for_timeout(900)
    pg.fill("#q", "旅行"); pg.wait_for_timeout(700)
    pg.click("#acts button:has-text('打开')"); pg.wait_for_timeout(900)
    pg.mouse.move(100, 540); pg.wait_for_timeout(1100)
    vw, vh = size(pg, "#vid")
    check(abs(vw / vh - 1) < 0.02 and vw > 330 and vh <= pg.locator(".player").bounding_box()["height"] + 1, "desktop: the square edit widens only as far as the picture can use (%d x %d)" % (vw, vh))
    shot(pg, "ratio-edit-square-desktop")
    b.close()

    b, pg = open_page(p, 390, 844)
    login(pg)
    home_check(pg, ".m-card", ".pic", "phone"); shot(pg, "ratio-home-phone")
    pg.fill("#m-q", "课程"); pg.wait_for_timeout(500)
    r = pics(pg, ".m-card", ".pic")
    check(len(r) == 1 and r[0][0] == "3:4" and abs(r[0][1] - 0.75) < 0.03, "phone: after searching, the card left keeps its own 3:4 shape")
    pg.fill("#m-q", "产品发布"); pg.wait_for_timeout(500)
    pg.locator(".m-card").first.click(); pg.wait_for_timeout(900)
    vw, vh = size(pg, "#m-vid"); pw, ph = size(pg, "#m-pic")
    check(vh >= 420 and abs(pw / ph - 9 / 16) < 0.02 and pw <= vw and ph <= vh, "phone: the video area stays %d px tall (at least half the screen) and the 9:16 picture inside is %d x %d, not squeezed" % (vh, pw, ph))
    shot(pg, "ratio-edit-portrait-phone")
    check(no_overflow(pg) and pg.locator("#m-list .mc").first.is_visible(), "phone: timeline and shot cards still fit under the tall video area")
    pg.click("#m-back"); pg.wait_for_timeout(900)
    pg.fill("#m-q", ""); pg.wait_for_timeout(400)
    pg.locator(".m-card.cur").click(); pg.wait_for_timeout(900)
    pw, ph = size(pg, "#m-pic")
    check(abs(pw / ph - 16 / 9) < 0.02, "phone: the 16:9 edit shows a wide picture (%d x %d) centred in the video area" % (pw, ph))
    shot(pg, "ratio-edit-wide-phone")
    b.close()
finish()
