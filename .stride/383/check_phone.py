"""Phone-width checks (real 390x844 viewport): separate portrait pages, thumb-reach layout, scope = see / audition / note / mark."""
import sys
sys.path.insert(0, __import__("pathlib").Path(__file__).parent.as_posix())
from _h import *

E = lambda pg, js: pg.evaluate("() => " + js)
vis = lambda pg, sel: pg.locator(sel).first.is_visible() if pg.locator(sel).count() else False
box = lambda pg, sel: pg.locator(sel).first.bounding_box()
W, H = 390, 844

with sync_playwright() as p:
    b, pg = open_page(p, W, H)
    check(vis(pg, "#m-auth") and not vis(pg, "#auth") and not vis(pg, "#authcard"), "phone shows its own login page, not the desktop one")
    for l in (1, 2, 3):
        pg.click('[data-l="%d"] >> visible=true' % l); pg.wait_for_timeout(300)
        r = box(pg, "#m-card")
        check(no_overflow(pg) and r["x"] >= 0 and r["x"] + r["width"] <= W and r["y"] + r["height"] <= H, "phone login layout %d fits the portrait screen" % l)
        check(box(pg, "#m-login .m-big")["height"] >= 48 and box(pg, "#m-lg-user")["height"] >= 48, "phone login layout %d has large tap targets" % l)
        shot(pg, "phone-login-%d" % l)
    pg.click('[data-l="1"] >> visible=true')
    r = box(pg, "#m-card")
    check(r["y"] > H * 0.4 and r["width"] >= W - 4, "default phone login is a bottom drawer across the full width")
    pg.click("#go-setpw"); pg.wait_for_timeout(200)
    for l in (1, 2, 3):
        pg.click('[data-l="%d"] >> visible=true' % l); pg.wait_for_timeout(300)
        r = box(pg, "#m-card")
        check(no_overflow(pg) and r["x"] >= 0 and r["x"] + r["width"] <= W and r["y"] + r["height"] <= H and vis(pg, "#m-pw-1"), "phone set-password layout %d fits" % l)
        shot(pg, "phone-setpw-%d" % l)
    pg.fill("#m-pw-1", "abc"); pg.click("#m-setpw .m-big")
    check("至少 8 位" in pg.inner_text("#m-pw-err"), "phone set-password refuses a short password with a message")

    pg.click("#go-login"); pg.click("#m-login .m-big"); pg.wait_for_timeout(300)
    check(pg.locator(".shrink").count() == 1, "phone login drawer shrinks into the avatar")
    shot(pg, "phone-login-shrinking")
    pg.wait_for_timeout(1700)
    a = box(pg, "#m-avatar")
    check(pg.locator(".shrink").count() == 0 and a["x"] > W - 80 and a["y"] < 200 and a["width"] >= 44, "avatar sits at the top right, at least 44 px")

    # home: its own structure
    check(not vis(pg, "#stage") and not vis(pg, "#acts") and not vis(pg, "#new-edit") and not vis(pg, "#tg-arch"), "phone home has no carousel, no new / rename / pin / archive controls")
    cards = pg.locator(".m-card"); c0 = cards.nth(0).bounding_box()
    check(cards.count() == 5 and c0["width"] >= W - 40 and c0["height"] > 280, "phone home is a vertical feed of large cards (%d cards, %dx%d)" % (cards.count(), c0["width"], c0["height"]))
    q = box(pg, "#m-q")
    check(q["y"] > H * 0.8 and q["height"] >= 48, "search box sits at the bottom within thumb reach")
    check(all(x["height"] >= 40 for x in [pg.locator("#m-chips button").nth(i).bounding_box() for i in range(5)]), "status filter chips are large")
    shot(pg, "phone-home")
    pg.click('#m-chips button:has-text("已通过")'); pg.wait_for_timeout(300)
    check(pg.locator(".m-card").count() == 1, "status chip filters the feed")
    pg.click('#m-chips button:has-text("全部")'); pg.fill("#m-q", "课程"); pg.wait_for_timeout(300)
    check(pg.locator(".m-card").count() == 1, "search narrows the feed")
    pg.fill("#m-q", ""); pg.wait_for_timeout(200)
    pg.click("#m-avatar"); pg.wait_for_timeout(500)
    check(vis(pg, "#m-logout") and not vis(pg, "#mk-invite") and "邀请" not in pg.inner_text("#m-menu"), "phone avatar menu is a bottom sheet without the invite link")
    shot(pg, "phone-menu")
    check(pg.inner_text("#m-menu-x").strip() == "" and pg.get_attribute("#m-menu-x", "aria-label") == "关闭", "the sheet close button is an icon with an accessible label")
    pg.click("#m-menu-x"); pg.wait_for_timeout(200)

    pg.click("#m-avatar"); pg.click("#m-logout"); pg.wait_for_timeout(300)
    check(vis(pg, "#m-auth"), "log out returns to the phone login")
    b.close()

    b, pg = open_page(p, W, H, reduced=True)
    login(pg, 200)
    check(pg.locator(".shrink").count() == 0 and vis(pg, "#m-avatar") and not vis(pg, "#m-card"), "phone with reduce-motion on: login switches directly")
    pg.click('[data-role="invited"]'); pg.wait_for_timeout(200)
    check(vis(pg, ".m-card"), "invited person gets the same phone pages")
    b.close()
finish()
