"""Check the actual MCP stdio transport, backend, and read-only storyboard page."""
import copy
import json
import os
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright

from check_comments import accounts
from check_page_review import signed_in_page
from check_review import CONTENT, EDIT_ID, put_content, read_back
from check_server import ROOT, auth, with_server


def rpc(method, params, message_id=None):
    message = {"jsonrpc": "2.0", "method": method, "params": params}
    if message_id is not None:
        message["id"] = message_id
    return message


def mcp(server, calls, token=None, *, cwd=ROOT):
    requests = [
        rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                           "clientInfo": {"name": "storyboard-check", "version": "1"}}, 1),
        rpc("notifications/initialized", {}),
        rpc("tools/list", {}, 2),
    ]
    for index, (name, arguments) in enumerate(calls, start=3):
        requests.append(rpc("tools/call", {"name": name, "arguments": arguments}, index))
    env = {**os.environ, "SBW_SERVER": server.url, "SBW_TOKEN": server.token if token is None else token}
    result = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "sbw_mcp.py")],
        input="\n".join(json.dumps(message) for message in requests) + "\n",
        cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, result.stderr
    messages = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    assert [item["id"] for item in messages] == list(range(1, len(requests)))
    assert messages[0]["result"]["protocolVersion"] == "2025-11-25"
    assert {tool["name"] for tool in messages[1]["result"]["tools"]} == {
        "list_storyboards", "get_storyboard", "update_shot_timing", "create_storyboard",
        "save_storyboard", "upload_storyboard_media", "submit_storyboard",
    }
    return [message["result"] for message in messages[2:]]


def update(**changes):
    args = {"edit_id": EDIT_ID, "shot_index": 1, "shot_id": 2,
            "expected_start": 4.5, "expected_end": 8, "start": 5.1, "end": 9}
    return "update_shot_timing", {**args, **changes}


def body(result):
    assert not result.get("isError"), result
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def error_text(result):
    assert result.get("isError") is True, result
    return " ".join(part.get("text", "") for part in result["content"])


def save(server):
    listing, current, changed, checked = map(body, mcp(server, [
        ("list_storyboards", {}), ("get_storyboard", {"edit_id": EDIT_ID}),
        update(), ("get_storyboard", {"edit_id": EDIT_ID}),
    ]))
    assert EDIT_ID in [edit["id"] for edit in listing["edits"]]
    assert current["edit"] == CONTENT
    expected = copy.deepcopy(CONTENT)
    expected["shots"][1].update(s=5.1, e=9)
    assert changed["edit"] == checked["edit"] == expected
    assert read_back(server, auth(server))["edit"] == expected


def reject(server):
    before = read_back(server, auth(server))
    cases = [
        (update(end=99), "超出视频长度"),
        (update(start=3), "重叠"),
        (update(expected_start=4.8), "镜头"),
        (update(shot_id=99), "镜头"),
    ]
    for result, (_, message) in zip(mcp(server, [call for call, _ in cases]), cases, strict=True):
        assert message in error_text(result)
    unauthorized, = mcp(server, [update()], token="invalid-mcp-test-token")
    assert error_text(unauthorized)
    assert read_back(server, auth(server)) == before


def page_test(server, data):
    owner_cookie, _ = accounts(server, data)
    errors = []
    url = f"{server.url}/edit.html?edit={EDIT_ID}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        page = signed_in_page(browser, server, owner_cookie, errors)
        page.goto(url)
        expect(page.locator("#shot2 .time")).to_contain_text("4.5")
        expect(page.locator("#shots .time input:visible")).to_have_count(0)
        expect(page.locator("#undo")).to_be_hidden()
        body(mcp(server, [update()])[0])
        page.reload()
        expect(page.locator("#shot2 .time")).to_contain_text("5.1")
        expect(page.locator("#t-shots .blk").nth(1)).to_have_attribute(
            "title", "镜头 2 · 5.1–9 秒（点一下跳到这里）"
        )
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator("#m-edit")).to_be_visible()
        expect(page.locator("#m-list .mc").nth(1)).to_contain_text("5.1")
        expect(page.locator("#shots .time input:visible")).to_have_count(0)
        expect(page.locator("#undo")).to_be_hidden()
        browser.close()
    assert not errors, errors


def run(server, data, section):
    put_content(server, auth(server))
    if section == "page":
        page_test(server, data)
    else:
        {"save": save, "reject": reject}[section](server)
    print(f"PASS {section}")


if __name__ == "__main__":
    with_server(lambda server, data: run(server, data, sys.argv[1]))
