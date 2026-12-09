"""Browser acceptance checks for task 392 against an isolated Storyboard backend."""
import sys

from playwright.sync_api import expect, sync_playwright

from check_auth import INVITED_NAME, INVITED_PW, OWNER_NAME, OWNER_PW, owner_cmd, req
from check_server import SAMPLE_ID, auth, local_edit, push, with_server


def edit_url(server):
    return f"{server.url}/edit.html?edit={SAMPLE_ID}"


def new_page(browser, errors, **options):
    context = browser.new_context(viewport={"width": 1280, "height": 800}, **options)
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    return page


def login(page, password=OWNER_PW):
    page.locator("#lg-user").fill(OWNER_NAME)
    page.locator("#lg-pass").fill(password)
    page.locator("#login-form button[type=submit]").click()


def invite(owner, guest):
    owner.locator("#avatar").click()
    owner.locator("#mk-invite").click()
    expect(owner.locator("#pick-mask")).to_be_visible()
    expect(owner.locator("#pick-list input[type=checkbox]").first).to_be_visible()
    owner.locator("#pick-list input[type=checkbox]").first.check()
    owner.locator("#pick-go").click()
    link = owner.locator("#inv-link")
    expect(link).to_contain_text("?invite=")
    url = link.inner_text().strip()
    owner.context.grant_permissions(["clipboard-read", "clipboard-write"])
    owner.locator("#inv-copy").click()
    expect(owner.locator("#toast")).to_contain_text("已复制")
    assert owner.evaluate("navigator.clipboard.readText()") == url
    guest.goto(url)
    expect(guest.locator("#setpw-form")).to_be_visible()
    guest.locator("#pw-name").fill(INVITED_NAME)
    guest.locator("#pw-1").fill(INVITED_PW)
    guest.locator("#pw-2").fill(INVITED_PW)
    guest.locator("#setpw-form button[type=submit]").click()
    expect(guest.locator("#home")).to_be_visible()
    assert "?invite=" not in guest.url
    return url


def check_invite(browser, server, errors):
    owner = new_page(browser, errors)
    owner.context.add_init_script("localStorage.setItem('sb-session', '{\"role\":\"owner\",\"name\":\"演示账号\"}')")
    owner.goto(server.url + "/index.html")
    expect(owner.locator("#login-form")).to_be_visible()
    owner.goto(edit_url(server))
    expect(owner.locator("#login-form")).to_be_visible()
    assert owner.request.get(f"{server.url}/api/edits").status == 401
    login(owner, "wrong-password")
    expect(owner.locator("#lg-err")).to_contain_text("名字或密码不对")
    login(owner)
    owner.wait_for_url(edit_url(server))
    owner.goto(server.url + "/index.html")
    expect(owner.locator("#home")).to_be_visible()
    guest = new_page(browser, errors, reduced_motion="reduce")
    url = invite(owner, guest)
    guest.reload()
    expect(guest.locator("#home")).to_be_visible()
    assert guest.request.get(server.url + "/api/auth/me").json()["user"]["role"] == "invited"
    reused = new_page(browser, errors)
    reused.goto(url)
    expect(reused.get_by_text("邀请链接已被使用", exact=False).first).to_be_visible()
    owner.locator("#avatar").click()
    owner.locator("#logout").click()
    expect(owner.locator("#login-form")).to_be_visible()


def check_motion(browser, server, errors):
    for setting in ("no-preference", "reduce"):
        page = new_page(browser, errors, reduced_motion=setting)
        page.goto(server.url + "/index.html")
        page.evaluate("""() => {
            window.authMotion = { shrink: false, fly: false };
            new MutationObserver(() => {
                if (document.querySelector('.shrink.shrinking')) authMotion.shrink = true;
                if (document.querySelector('#home.in')) authMotion.fly = true;
            }).observe(document.body, {childList: true, attributes: true, subtree: true});
        }""")
        login(page)
        expect(page.locator("#avatar")).to_be_visible()
        expect(page.locator("#auth")).to_be_hidden()
        animated = setting == "no-preference"
        assert page.evaluate("authMotion") == {"shrink": animated, "fly": animated}


def check_roles(browser, server, errors):
    owner = new_page(browser, errors, reduced_motion="reduce")
    owner.goto(server.url + "/index.html")
    login(owner)
    expect(owner.locator("#new-edit")).to_be_visible()
    expect(owner.locator(".cv:not(.gone) .gear").first).to_be_visible()
    guest = new_page(browser, errors, reduced_motion="reduce")
    invite(owner, guest)
    expect(guest.locator("#new-edit")).to_be_hidden()
    expect(guest.locator(".cv .gear:visible")).to_have_count(0)
    guest.locator(".cv:not(.gone)").first.click(button="right")
    expect(guest.locator("#cmenu")).to_be_hidden()
    guest.locator("#avatar").click()
    expect(guest.locator("#mk-invite")).to_be_hidden()
    for page, visible in ((owner, True), (guest, False)):
        page.goto(edit_url(server))
        expect(page.locator("#ed-status")).to_have_text("待审阅")
        assertion = expect(page.locator("#rb-ok"))
        (assertion.to_be_visible if visible else assertion.to_be_hidden)()
        expect(page.locator("#undo, #shots .time input")).to_have_count(0)


def check_data(browser, server, errors):
    page = new_page(browser, errors, reduced_motion="reduce")
    local_requests = []
    page.on("request", lambda r: local_requests.append(r.url) if "/edits/" in r.url
            and "/api/edits/" not in r.url else None)
    media = []
    page.on("response", lambda r: media.append(r.url) if r.ok and "/media/" in r.url else None)
    page.add_init_script("""(() => {
        window.lastAudio = '';
        const play = HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play = function () {
            if (this instanceof HTMLAudioElement) window.lastAudio = this.src;
            return play.call(this);
        };
    })()""")
    page.goto(server.url + "/index.html")
    login(page)
    sample = local_edit()
    expect(page.locator(".cv:not(.gone)")).to_have_count(2)
    page.locator("#q").fill("没有太大关系")
    page.locator("#q").press("Enter")
    expect(page.locator(".cv:not(.gone)")).to_have_count(1)
    page.locator("#open-all").click()
    expect(page.locator(".tile")).to_have_count(1)
    page.locator(".tile").click()
    expect(page.locator("#shots .shot")).to_have_count(len(sample["shots"]))
    page.wait_for_function("document.querySelector('#v').videoWidth > 0")
    assert f"/media/{SAMPLE_ID}/" in page.locator("#v").evaluate("(v) => v.currentSrc")
    assert any(f"/media/{SAMPLE_ID}/frames/" in url for url in media)
    expect(page.locator("#t-shots .blk")).to_have_count(len(sample["shots"]))
    page.locator("#t-shots .blk").first.click()
    page.wait_for_function("document.querySelector('#v').currentTime > 0")
    page.locator("#t-sfx .mk").first.click()
    page.wait_for_function("lastAudio.includes('/sfx/')")
    assert not local_requests, local_requests


def run(server, data, section):
    result = owner_cmd(data)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    if section in ("data", "invite"):
        push(server)
    if section == "data":
        code, _, _ = req("POST", server.url + "/api/edits", {"title": "还没有内容"}, auth(server))
        assert code == 200
    elif section == "roles":
        code, _, _ = req("PUT", f"{server.url}/api/edits/{SAMPLE_ID}/data",
                         {"edit": local_edit(), "status": "待审阅"}, auth(server))
        assert code == 200
    checks = {"invite": check_invite, "motion": check_motion, "roles": check_roles, "data": check_data}
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        checks[section](browser, server, errors)
        browser.close()
    assert not errors, errors
    print(f"PASS {section}")


if __name__ == "__main__":
    with_server(lambda server, data: run(server, data, sys.argv[1]))
