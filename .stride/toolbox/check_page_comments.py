"""Exercise storyboard comments through the real web page and an isolated backend."""
import sys

from playwright.sync_api import expect, sync_playwright

from check_auth import use
from check_comments import accounts, collect, get_comments, patch_comment, start_wait
from check_page_auth import new_page
from check_server import SAMPLE_ID, auth, local_edit, with_server
from check_auth import INVITED_NAME, OWNER_NAME, req


def editor(browser, server, errors, cookie, suffix=""):
    page = new_page(browser, errors, reduced_motion="reduce")
    name, value = cookie.split("=", 1)
    page.context.add_cookies([{"name": name, "value": value, "url": server.url}])
    page.goto(f"{server.url}/edit.html?edit={SAMPLE_ID}{suffix}")
    expect(page.locator("#shots .shot").nth(1)).to_be_visible()
    return page


def shot(page, index=0):
    page.locator("#shots .shot").nth(index).click()
    expect(page.locator("#m-full")).to_be_visible()
    return page.locator(".mc-comp input")


def assert_draft(page, text):
    expect(page.get_by_text("草稿已保存", exact=False).first).to_be_visible()
    expect(page.locator(".mc-comp input")).to_have_value(text)


def delivery(browser, server, errors, owner_cookie, guest_cookie):
    guest = editor(browser, server, errors, guest_cookie)
    w = start_wait(server)
    try:
        shot(guest).fill("第一镜的草稿")
        assert_draft(guest, "第一镜的草稿")
        assert w.poll() is None
        assert get_comments(server, auth(server), SAMPLE_ID)[1]["comments"] == []
        guest.reload()
        expect(shot(guest)).to_have_value("第一镜的草稿")
        guest.locator("#ms-close").click()
        shot(guest, 1).fill("第二镜的草稿")
        guest.get_by_role("button", name="发送意见", exact=True).click()
        code, out, error = collect(w)
        assert code == 0, error
        assert INVITED_NAME in out and "第一镜的草稿" in out and "第二镜的草稿" in out
        guest.reload()
        shot(guest)
        expect(guest.locator("#m-full .notes")).to_contain_text("第一镜的草稿")
    finally:
        if w.poll() is None:
            w.terminate()
            w.communicate()
    panel = editor(browser, server, errors, owner_cookie, "&panel=1")
    w = start_wait(server)
    try:
        shot(panel).fill("侧边栏即时意见")
        assert w.poll() is None
        panel.get_by_role("button", name="保存并发送", exact=True).click()
        code, out, error = collect(w)
        assert code == 0, error
        assert OWNER_NAME in out and "侧边栏即时意见" in out
    finally:
        if w.poll() is None:
            w.terminate()
            w.communicate()


def status(browser, server, errors, owner_cookie, guest_cookie):
    guest = editor(browser, server, errors, guest_cookie)
    owner = editor(browser, server, errors, owner_cookie)
    shot(owner)
    shot(guest).fill("这里要重新对齐字幕")
    guest.get_by_role("button", name="发送意见", exact=True).click()
    notes = owner.locator("#m-full .notes")
    expect(notes).to_contain_text("这里要重新对齐字幕", timeout=10000)
    expect(notes).to_contain_text(INVITED_NAME)
    expect(notes).to_contain_text("待处理")
    rows = get_comments(server, use(owner_cookie), SAMPLE_ID)[1]["comments"]
    cid = next(row["id"] for row in rows if row["text"] == "这里要重新对齐字幕")
    for payload in ({"status": "已处理"}, {"status": "需要你回答", "question": "从哪一秒开始？"}):
        code, _, _ = patch_comment(server, auth(server), cid, payload, SAMPLE_ID)
        assert code == 200
        expect(notes).to_contain_text(payload["status"], timeout=10000)
        if "question" in payload:
            expect(notes).to_contain_text(payload["question"])


def run(server, data, section):
    owner, guest = accounts(server, data)
    code, _, _ = req("PUT", f"{server.url}/api/edits/{SAMPLE_ID}/data",
                     {"edit": local_edit()}, auth(server))
    assert code == 200
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        {"delivery": delivery, "status": status}[section](browser, server, errors, owner, guest)
        browser.close()
    assert not errors, errors
    print(f"PASS {section}")


if __name__ == "__main__":
    with_server(lambda server, data: run(server, data, sys.argv[1]))
