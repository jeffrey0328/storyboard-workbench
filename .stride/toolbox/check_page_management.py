"""Exercise real homepage edit management using an isolated backend and Edge."""
import sys

from playwright.sync_api import expect, sync_playwright

from check_comments import accounts
from check_edits import days_ago, list_body, make_edit
from check_page_review import signed_in_page
from check_server import auth, with_server


def create(page, server, guest):
    page.goto(server.url + "/index.html")
    page.evaluate("window.sameHomeDocument = true")
    page.locator("#new-edit").click()
    page.locator("#dlg-in").fill("新建的样片")
    page.locator("#dlg button[type=submit]").click()
    expect(page.locator(".cv.cur h3")).to_have_text("新建的样片")
    expect(page.locator(".cv.cur .st")).to_have_text("规划中")
    expect(page.locator(".cv.cur .pic")).not_to_have_class("pic has")
    assert page.evaluate("window.sameHomeDocument")
    row = next(r for r in list_body(server, auth(server)) if r["title"] == "新建的样片")
    assert row["status"] == "规划中" and row["shot_count"] == 0
    page.locator(".cv.cur").click()
    page.wait_for_url(f"**/edit.html?edit={row['id']}")
    expect(page.get_by_text("暂时没有镜头", exact=False).first).to_be_visible()
    guest.goto(server.url + "/index.html")
    expect(guest.locator("#new-edit")).to_be_hidden()
    expect(guest.locator(".cv:not(.gone) .gear:visible")).to_have_count(0)


def open_menu(page, action):
    page.locator(".cv.cur .gear").click()
    page.locator(f"#cmenu [data-act={action}]").click()


def organize(page, server, _guest):
    make_edit(server, auth(server), "leading-edit", "较新的剪辑", days_ago(1))
    make_edit(server, auth(server), "other-edit", "旧的剪辑", days_ago(2))
    page.goto(server.url + "/index.html")
    expect(page.locator(".cv.cur h3")).to_have_text("较新的剪辑")
    page.locator("#next").click()
    expect(page.locator(".cv.cur h3")).to_have_text("旧的剪辑")
    open_menu(page, "pin")
    expect(page.locator(".cv.cur .tags")).to_contain_text("置顶")
    expect(page.locator("#prev")).to_be_disabled()
    open_menu(page, "rename")
    page.locator("#dlg-in").fill("改名后的剪辑")
    page.locator("#dlg button[type=submit]").click()
    expect(page.locator(".cv.cur h3")).to_have_text("改名后的剪辑")
    page.locator("#open-all").click()
    expect(page.locator(".tile h3")).to_have_text(["改名后的剪辑", "较新的剪辑"])
    page.locator("#back-home").click()
    page.evaluate("""() => {
        window.cardFade = false;
        document.querySelector('#stage').addEventListener('transitionrun', event => {
            if (event.propertyName === 'opacity' && event.target.matches('.cv.gone')) window.cardFade = true;
        });
    }""")
    page.locator(".cv.cur").click(button="right")
    page.locator("#cmenu [data-act=archive]").click()
    expect(page.locator(".cv:not(.gone)")).to_have_count(1)
    expect(page.locator(".cv:not(.gone) h3")).to_have_text("较新的剪辑")
    page.wait_for_function("window.cardFade")
    page.locator("#open-all").click()
    expect(page.locator(".tile h3")).to_have_text("较新的剪辑")
    expect(page.get_by_text("显示已归档", exact=False)).to_have_count(0)
    page.reload()
    expect(page.locator(".cv:not(.gone) h3")).to_have_text("较新的剪辑")
    assert [row["id"] for row in list_body(server, auth(server))] == ["leading-edit"]


def run(server, data, section):
    owner_cookie, guest_cookie = accounts(server, data)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        owner = signed_in_page(browser, server, owner_cookie, errors)
        owner.emulate_media(reduced_motion="no-preference")
        guest = signed_in_page(browser, server, guest_cookie, errors)
        {"create": create, "organize": organize}[section](owner, server, guest)
        browser.close()
    assert not errors, errors
    print(f"PASS {section}")


if __name__ == "__main__":
    with_server(lambda server, data: run(server, data, sys.argv[1]))
