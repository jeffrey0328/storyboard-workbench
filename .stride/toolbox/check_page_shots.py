"""Browser acceptance checks for editing storyboard shot boundaries and undo."""
import sys

from playwright.sync_api import expect, sync_playwright

from check_comments import accounts
from check_page_review import signed_in_page
from check_review import EDIT_ID, put_content, read_back
from check_server import auth, with_server


def field(page, boundary):
    return page.locator(f"#shot2 input[data-f={boundary}]")


def change(page, boundary, value):
    field(page, boundary).fill(str(value))
    field(page, boundary).press("Enter")


def time_block(page, text):
    expect(page.locator("#t-shots .blk").nth(1)).to_have_attribute("title", text, timeout=7000)


def saved(server):
    return [(s["s"], s["e"]) for s in read_back(server, auth(server))["edit"]["shots"]]


def save(page, server, _guest):
    time_block(page, "镜头 2 · 4.5–8 秒（点一下跳到这里）")
    change(page, "s", 5.1)
    time_block(page, "镜头 2 · 5.1–8 秒（点一下跳到这里）")
    assert saved(server) == [(0, 4), (5.1, 8)]
    page.reload()
    expect(field(page, "s")).to_have_value("5.1")
    change(page, "e", 99)
    expect(page.locator("#toast")).to_contain_text("终点超出视频长度")
    expect(field(page, "e")).to_have_value("8.0")
    change(page, "s", 3)
    expect(page.locator("#toast")).to_contain_text("重叠")
    expect(field(page, "s")).to_have_value("5.1")
    block = page.locator("#t-shots .blk").nth(1)
    block.scroll_into_view_if_needed()
    box = block.bounding_box()
    assert box
    page.mouse.move(box["x"] + 12, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + 40, box["y"] + box["height"] / 2, steps=5)
    page.mouse.up()
    assert saved(server) == [(0, 4), (5.1, 8)]


def undo(page, server, _guest):
    for boundary, value, display in (
        ("s", 4.8, "4.8–8"), ("e", 8.7, "4.8–8.7"), ("s", 5.1, "5.1–8.7")
    ):
        change(page, boundary, value)
        time_block(page, f"镜头 2 · {display} 秒（点一下跳到这里）")
    page.locator("#undo").click()
    time_block(page, "镜头 2 · 4.8–8.7 秒（点一下跳到这里）")
    page.locator("#ed-title").click()
    page.keyboard.press("Control+z")
    time_block(page, "镜头 2 · 4.8–8 秒（点一下跳到这里）")
    page.locator("#undo").click()
    time_block(page, "镜头 2 · 4.5–8 秒（点一下跳到这里）")
    assert saved(server) == [(0, 4), (4.5, 8)]
    page.reload()
    expect(field(page, "s")).to_have_value("4.5")
    expect(field(page, "e")).to_have_value("8.0")
    expect(page.locator("#undo")).to_be_disabled()


def scope(page, _server, guest):
    expect(field(page, "s")).to_be_editable()
    expect(field(page, "e")).to_be_editable()
    expect(page.locator("#undo")).to_be_visible()
    expect(guest.locator("#shots .time input:visible")).to_have_count(0)
    expect(guest.locator("#undo")).to_be_hidden()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator("#m-edit")).to_be_visible()
    expect(page.locator("#shots .time input:visible")).to_have_count(0)
    expect(page.locator("#undo")).to_be_hidden()


def run(server, data, section):
    owner_cookie, guest_cookie = accounts(server, data)
    put_content(server, auth(server))
    url = f"{server.url}/edit.html?edit={EDIT_ID}"
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        owner = signed_in_page(browser, server, owner_cookie, errors)
        guest = signed_in_page(browser, server, guest_cookie, errors)
        for page in (owner, guest):
            page.goto(url)
            expect(page.locator("#shot2")).to_be_visible()
        {"save": save, "undo": undo, "scope": scope}[section](owner, server, guest)
        browser.close()
    assert not errors, errors
    print(f"PASS {section}")


if __name__ == "__main__":
    with_server(lambda server, data: run(server, data, sys.argv[1]))
