"""Checks: login and set-password layouts, shrink-to-avatar animation, invite link, home housekeeping."""
import sys
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *

with sync_playwright() as p:
    b, pg = open_page(p)
    for mode, btn in (("login", "#go-login"), ("setpw", "#go-setpw")):
        pg.click(btn)
        for l in (1, 2, 3):
            pg.click('#lsw [data-l="%d"]' % l); pg.wait_for_timeout(250)
            card = pg.locator("#authcard").bounding_box()
            ok = card and card["x"] >= 0 and card["y"] >= 0 and card["x"] + card["width"] <= 1280 and card["y"] + card["height"] <= 800
            check(ok and pg.get_attribute("#auth", "data-layout") == str(l), "%s layout %d fits the screen" % (mode, l))
            shot(pg, "%s-layout-%d" % (mode, l))
    check(pg.is_visible("#pw-name") and pg.is_visible("#pw-1") and pg.is_visible("#pw-2"), "set-password form shows name, password, repeat")
    pg.fill("#pw-1", "abc"); pg.click("#setpw-form .btn")
    check("至少 8 位" in pg.inner_text("#pw-err"), "short password is refused with a message")
    pg.fill("#pw-1", "Abcdef12!"); pg.fill("#pw-2", "other"); pg.click("#setpw-form .btn")
    check("不一样" in pg.inner_text("#pw-err"), "mismatched password is refused with a message")

    pg.click("#go-login"); pg.click('#lsw [data-l="2"]'); pg.wait_for_timeout(200)
    pg.click("#login-form .btn"); pg.wait_for_timeout(300)
    check(pg.locator(".shrink").count() == 1, "login box becomes a shrinking copy that flies to the avatar")
    shot(pg, "login-shrinking")
    pg.wait_for_timeout(1700)
    check(pg.locator(".shrink").count() == 0 and not pg.is_visible("#authcard"), "login box is gone after the shrink")
    check(pg.is_visible("#avatar") and "pre" not in (pg.get_attribute("#home", "class") or ""), "avatar at top right, home content shown")
    check(pg.locator(".cv:not(.gone)").count() >= 3, "carousel cards flew in")
    shot(pg, "home-desktop")

    pg.click("#avatar"); check(pg.is_visible("#mk-invite"), "avatar menu offers the invite link")
    pg.click("#mk-invite")
    check(pg.inner_text("#inv-link").startswith("https://") and pg.is_visible("#inv-copy"), "invite link generated with copy button")
    pg.wait_for_timeout(400); shot(pg, "invite-link")
    check(pg.inner_text("#inv-close").strip() == "" and pg.get_attribute("#inv-close", "aria-label") == "关闭" and pg.locator("#inv-close svg").count() == 1, "the invite panel close button is an icon with an accessible label")
    pg.click("#inv-close")

    n0 = pg.locator(".cv:not(.gone)").count()
    pg.click("#new-edit"); pg.fill("#dlg-in", "新建的测试剪辑"); pg.click("#dlg .btn"); pg.wait_for_timeout(700)
    check("新建的测试剪辑" in pg.inner_text(".cv.cur") and "规划中" in pg.inner_text(".cv.cur"), "new edit asks only for a name and starts as 规划中")
    pg.click("#acts button:has-text('改名')"); pg.fill("#dlg-in", "改过名字"); pg.click("#dlg .btn"); pg.wait_for_timeout(300)
    check("改过名字" in pg.inner_text(".cv.cur"), "rename works")
    pg.click("#acts button:has-text('置顶')"); pg.wait_for_timeout(500)
    check("置顶" in pg.inner_text(".cv.cur .tags"), "pin shows the pinned tag")
    pg.click("#acts button:has-text('归档')"); pg.wait_for_timeout(600)
    check(pg.locator(".cv:not(.gone)", has_text="改过名字").count() == 0, "archived edit disappears from the carousel")
    pg.click("#tg-arch"); pg.wait_for_timeout(700)
    check(pg.locator(".cv:not(.gone)", has_text="改过名字").count() == 1 and pg.locator(".cv.arch:not(.gone) .tag.gray").count() >= 1, "show-archived brings it back with an archived tag")
    shot(pg, "home-archived-shown")
    pg.click("#acts button:has-text('取消归档')"); pg.wait_for_timeout(300)
    pg.fill("#q", "周报"); pg.wait_for_timeout(500)
    check(pg.locator(".cv:not(.gone)").count() == 1, "search narrows the carousel")
    pg.fill("#q", "")

    pg.evaluate("document.querySelector('[data-role=invited]').click()"); pg.wait_for_timeout(300)
    check(not any(pg.is_visible(s) for s in ("#new-edit", "#tg-arch", "#acts .own")), "invited person sees no new/archive/rename/pin controls")
    pg.click("#avatar"); check(not pg.is_visible("#mk-invite"), "invited person cannot generate invite links")
    b.close()

    b, pg = open_page(p, reduced=True)
    pg.click("#login-form .btn"); pg.wait_for_timeout(150)
    check(pg.locator(".shrink").count() == 0 and pg.is_visible("#avatar") and not pg.is_visible("#authcard"), "with reduce-motion on, login switches directly with no animation")
    b.close()
finish()
