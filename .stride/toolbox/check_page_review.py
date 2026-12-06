"""Exercise the storyboard review loop with the backend and two browser accounts."""
from playwright.sync_api import expect, sync_playwright

from check_comments import accounts
from check_edits import sbw
from check_page_auth import new_page
from check_review import EDIT_ID, put_content
from check_server import auth, with_server


def signed_in_page(browser, server, cookie, errors):
    page = new_page(browser, errors, reduced_motion="reduce")
    name, value = cookie.split("=", 1)
    page.context.add_cookies([{"name": name, "value": value, "url": server.url}])
    return page


def agent_submit(server):
    result = sbw(server, "submit", EDIT_ID)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")


def check_home(page, status):
    page.locator("#back").click()
    expect(page.locator(".cv:not(.gone) .st")).to_have_text(status)
    page.locator("#open-all").click()
    expect(page.locator(".tile .st")).to_have_text(status)


def run(server, data):
    owner_cookie, guest_cookie = accounts(server, data)
    put_content(server, auth(server))
    edit_url = f"{server.url}/edit.html?edit={EDIT_ID}"
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        owner = signed_in_page(browser, server, owner_cookie, errors)
        guest = signed_in_page(browser, server, guest_cookie, errors)
        owner.goto(edit_url)
        guest.goto(edit_url)
        expect(owner.locator("#ed-status")).to_have_text("规划中")
        expect(owner.locator("#rb-ok")).to_be_hidden()
        agent_submit(server)
        expect(owner.locator("#ed-status")).to_have_text("待审阅", timeout=10000)
        expect(owner.locator("#rb-ok")).to_be_visible()
        expect(owner.locator("#rb-no")).to_be_visible()
        expect(guest.locator("#ed-status")).to_have_text("待审阅", timeout=10000)
        expect(guest.locator("#rb-ok")).to_be_hidden()
        expect(guest.locator("#rb-no")).to_be_hidden()
        owner.locator("#rb-ok").click()
        expect(owner.locator("#ed-status")).to_have_text("已通过")
        check_home(owner, "已通过")
        owner.locator(".tile").click()
        expect(owner.locator("#ed-status")).to_have_text("已通过")
        agent_submit(server)
        expect(owner.locator("#rb-no")).to_be_visible(timeout=10000)
        owner.locator("#rb-no").click()
        owner.locator("#rb-cancel").click()
        expect(owner.locator("#ed-status")).to_have_text("待审阅")
        owner.locator("#rb-no").click()
        owner.locator("#rb-send").click()
        expect(owner.locator("#ed-status")).to_have_text("返工中")
        check_home(owner, "返工中")
        browser.close()
    assert not errors, errors
    print("PASS page review")


if __name__ == "__main__":
    with_server(run)
