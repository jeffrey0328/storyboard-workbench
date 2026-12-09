"""任务 410 自测：LRU 容量清理、手动保留豁免、同浏览器换账号隔离。
主检查（check_offline.py）未覆盖清理部分，这里用真实服务器＋无头 Edge 实测。
做法：缓存两条剪辑（样片甲 34MB＋小文件乙），把上限设到两者之间触发清理，
验证最久未看的被清；重新看甲并标记保留后再收紧上限，验证保留的不清；
最后断网看首页只列还在缓存里的剪辑，并在同一浏览器退出换账号验证隔离。
"""
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "toolbox"))
from check_server import SAMPLE_ID, push, with_server, auth
from check_auth import owner_cmd, OWNER_NAME, OWNER_PW
from playwright.sync_api import sync_playwright

B_ID = "cache-beta"
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def api(srv, method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(srv.url + path, method=method, data=data,
                                 headers={**auth(srv), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read()


def login(pg, srv):
    pg.goto(srv.url + "/index.html")
    pg.wait_for_timeout(700)
    pg.fill("#lg-user", OWNER_NAME)
    pg.fill("#lg-pass", OWNER_PW)
    pg.click("#login-form button[type=submit]")
    pg.wait_for_timeout(1000)


def cache_list(pg):
    return pg.evaluate("window.SBW.cache.list()")


def ids(lst):
    return sorted(e["id"] for e in lst["edits"])


def run(srv, data):
    owner_cmd(data)
    push(srv)
    # 第二条剪辑：小视频（内容不必可播，缓存只看请求），真实接口建立
    edit_b = {"D": 4, "SFX": {}, "sfx": [], "cards": [], "cuts": [], "subs": [],
              "video": "final.mp4", "ratio": "16:9", "title": "缓存乙",
              "shots": [{"id": 1, "s": 0, "e": 4, "title": "测试镜", "form": "口播",
                         "sub": "", "why": "", "frames": []}]}
    api(srv, "PUT", f"/api/edits/{B_ID}/data", {"title": "缓存乙", "edit": edit_b})
    api(srv, "PUT", f"/api/edits/{B_ID}/media/final.mp4", raw=os.urandom(300 * 1024))

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel="msedge")
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        login(pg, srv)
        pg.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
        pg.wait_for_timeout(4000)  # 34MB 整文件入缓存
        pg.goto(srv.url + "/edit.html?edit=" + B_ID)
        pg.wait_for_timeout(1500)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        lst = cache_list(pg)
        print("缓存账本:", json.dumps(lst, ensure_ascii=False))
        size_a = next(e["size"] for e in lst["edits"] if e["id"] == SAMPLE_ID)
        size_b = next(e["size"] for e in lst["edits"] if e["id"] == B_ID)
        check(ids(lst) == sorted([SAMPLE_ID, B_ID]), "看过的两条剪辑都进了缓存")

        # 1) 上限设在两条之间：最久未看的甲应被整条清掉，乙留下
        pg.evaluate("window.SBW.cache.setCap(%d)" % (size_a + size_b - 1))
        pg.wait_for_timeout(400)
        lst = cache_list(pg)
        check(ids(lst) == [B_ID], "超上限后最久未看的甲被清掉，只剩乙")
        ctx.set_offline(True)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        check(pg.locator("#stage .cv").count() == 1, "断网首页只列还在缓存里的乙")
        check("离线可看" in pg.inner_text("body"), "卡片带离线可看标记")
        ctx.set_offline(False)

        # 2) 恢复上限，重新看甲（甲变回最近看过），标记保留甲，再收紧上限：乙被清、甲不动
        pg.evaluate("window.SBW.cache.setCap(2 * 1024 * 1024 * 1024)")
        pg.goto(srv.url + "/edit.html?edit=" + SAMPLE_ID)
        pg.wait_for_timeout(4000)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1000)
        pg.evaluate("window.SBW.cache.pin('%s', true)" % SAMPLE_ID)
        lst = cache_list(pg)
        size_a = next(e["size"] for e in lst["edits"] if e["id"] == SAMPLE_ID)
        check(next(e["pinned"] for e in lst["edits"] if e["id"] == SAMPLE_ID), "甲已标记保留")
        pg.evaluate("window.SBW.cache.setCap(%d)" % (size_a + 100 * 1024))
        pg.wait_for_timeout(400)
        lst = cache_list(pg)
        check(ids(lst) == [SAMPLE_ID], "再超上限时清掉的是乙，保留的甲不动")

        # 3) 上限收到比甲还小：保留豁免，甲仍在（用量可超上限）
        pg.evaluate("window.SBW.cache.setCap(1)")
        pg.wait_for_timeout(400)
        lst = cache_list(pg)
        check(ids(lst) == [SAMPLE_ID], "上限极小时保留的甲也不被清")
        check(lst["used"] > lst["cap"], "保留豁免时用量允许超过上限")
        ctx.set_offline(True)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        check(pg.locator("#stage .cv").count() == 1, "断网首页仍列保留的甲")
        check("离线可看" in pg.inner_text("body"), "甲卡片带离线可看标记")

        # 4) 同一浏览器退出换账号：新账号断网看不到甲的缓存
        ctx.set_offline(False)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1000)
        pg.click("#avatar")
        pg.click("#logout")
        pg.wait_for_timeout(1000)
        pg.click("#to-register")
        pg.fill("#rg-name", "隔离丙")
        pg.fill("#rg-1", "register-pass-123")
        pg.click("#register-form button[type=submit]")
        pg.wait_for_timeout(1200)
        ctx.set_offline(True)
        pg.goto(srv.url + "/index.html")
        pg.wait_for_timeout(1200)
        check(pg.locator("#stage .cv").count() == 0, "换账号后断网首页看不到前一账号的缓存")
        check(not errs, "无脚本错误 %s" % errs)
        ctx.close()
        b.close()


if __name__ == "__main__":
    with_server(run)
    if fails:
        print("FAIL:", len(fails))
        sys.exit(1)
    print("OK: lru-pin-isolation")
