"""Check the real MCP workflow and the extracted OpenCode V2 plugin."""

import argparse
import base64
import copy
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from check_auth import OWNER_NAME, OWNER_PW
from check_comments import accounts
from check_page_review import signed_in_page
from check_shot_mcp import body, error_text, mcp
from check_server import ROOT, free_port, with_server

sys.path.insert(0, str(Path(ROOT) / "tools"))
from build_opencode_plugin import PACKAGE, PLUGIN, build


NAMES = {
    "create_storyboard", "list_storyboards", "get_storyboard", "save_storyboard",
    "upload_storyboard_media", "submit_storyboard", "update_shot_timing",
}


def make_fixture(folder, browser):
    guidance = (PLUGIN / "skills/storyboard-workflow/SKILL.md").read_text(encoding="utf-8")
    edit = json.loads(re.search(r"```json\n(.*?)\n```", guidance, re.S)[1])
    (folder / "frames").mkdir(parents=True, exist_ok=True)
    page = browser.new_page()
    video, frame = page.evaluate("""async () => {
        const canvas = document.createElement('canvas');
        canvas.width = 320; canvas.height = 180;
        const ctx = canvas.getContext('2d');
        const draw = (second) => {
          ctx.fillStyle = second < 1.5 ? '#143b73' : '#8b510e';
          ctx.fillRect(0, 0, 320, 180);
          ctx.fillStyle = 'white';
          ctx.font = '24px sans-serif';
          ctx.fillText(second < 1.5 ? 'BLUE TITLE CARD' : 'GOLD TITLE CARD', 30, 90);
          ctx.fillRect(25, 125, 270 * Math.min(second / 3, 1), 4);
        };
        draw(0.5);
        const frame = canvas.toDataURL('image/jpeg');
        const stream = canvas.captureStream(24);
        const recorder = new MediaRecorder(stream, {mimeType: 'video/webm;codecs=vp8'});
        const blob = new Promise(resolve => {
          const parts = [];
          recorder.ondataavailable = ({data}) => parts.push(data);
          recorder.onstop = () => resolve(new Blob(parts, {type: 'video/webm'}));
        });
        const start = performance.now();
        recorder.start();
        const timer = setInterval(() => draw((performance.now() - start) / 1000), 40);
        await new Promise(resolve => setTimeout(resolve, 3100));
        clearInterval(timer);
        recorder.stop();
        const video = await blob;
        stream.getTracks().forEach(track => track.stop());
        return [await new Promise(resolve => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.readAsDataURL(video);
        }), frame];
    }""")
    page.close()
    for path, data in ((edit["video"], video), ("frames/opening.jpg", frame)):
        (folder / path).write_bytes(base64.b64decode(data.split(",", 1)[1]))
    (folder / "storyboard.json").write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return edit


def verify_workflow(server, data):
    owner_cookie, _ = accounts(server, data)
    with tempfile.TemporaryDirectory(prefix="sbw-workflow-") as scratch, sync_playwright() as playwright:
        folder = Path(scratch) / "workspace"
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        edit = make_fixture(folder, browser)

        def call(name, **args):
            return mcp(server, [(name, args)], cwd=folder)[0]

        def read_edit(edit_id):
            return body(call("get_storyboard", edit_id=edit_id))

        record = body(call("create_storyboard", title=edit["title"]))
        edit_id = record["id"]
        assert record["status"] == "规划中" and record["edit"] is None
        assert edit_id in {row["id"] for row in body(call("list_storyboards"))["edits"]}
        assert "资料" in error_text(call("submit_storyboard", edit_id=edit_id))
        assert read_edit(edit_id) == record
        assert "新建" in error_text(call("save_storyboard", edit_id="not-created", edit=edit))
        invalid = copy.deepcopy(edit)
        invalid["shots"][1]["s"] = 1
        assert "重叠" in error_text(call("save_storyboard", edit_id=edit_id, edit=invalid))
        invalid["shots"][1]["s"] = 1.5
        invalid["shots"][1]["e"] = 4
        assert "超出" in error_text(call("save_storyboard", edit_id=edit_id, edit=invalid))
        assert error_text(call("save_storyboard", edit_id=edit_id, edit=edit, status="已通过"))
        assert read_edit(edit_id) == record
        saved = body(call("save_storyboard", edit_id=edit_id, edit=edit))
        assert saved["status"] == "规划中" and saved["edit"] == edit
        missing = error_text(call("submit_storyboard", edit_id=edit_id))
        assert "demo.webm" in missing and "frames/opening.jpg" in missing
        assert read_edit(edit_id) == saved

        def upload(local, remote):
            return call("upload_storyboard_media", edit_id=edit_id, local_path=str(local), media_path=remote)

        outside = folder.parent / "outside.jpg"
        outside.write_bytes(b"outside workspace")
        for local in ("../outside.jpg", outside):
            assert "工作区" in error_text(upload(local, "frames/opening.jpg"))
        link = folder / "outside-link.jpg"
        try:
            link.symlink_to(outside)
        except OSError:
            pass  # Creating a symlink on Windows can require additional privileges.
        else:
            assert "工作区" in error_text(upload(link, "frames/opening.jpg"))
        for remote in ("../demo.webm", "/demo.webm", r"outside\demo.webm", "https://example.invalid/a.webm"):
            assert error_text(upload("demo.webm", remote))
        video_size = (folder / "demo.webm").stat().st_size
        assert body(upload("demo.webm", "demo.webm"))["size"] == video_size
        assert body(upload("demo.webm", "demo.webm"))["size"] == video_size
        missing = error_text(call("submit_storyboard", edit_id=edit_id))
        assert "frames/opening.jpg" in missing and "demo.webm" not in missing
        assert read_edit(edit_id) == saved
        frame = "frames/opening.jpg"
        assert body(upload(folder / frame, frame))["size"] == (folder / frame).stat().st_size
        submitted = body(call("submit_storyboard", edit_id=edit_id))
        url = f"{server.url}/edit.html?edit={edit_id}"
        assert submitted["url"] == url and submitted["status"] == "待审阅"
        assert read_edit(edit_id)["edit"] == edit
        assert "规划中" in error_text(call("save_storyboard", edit_id=edit_id, edit=edit))
        assert [row["id"] for row in body(call("list_storyboards"))["edits"]] == [edit_id]

        errors = []
        page = signed_in_page(browser, server, owner_cookie, errors)
        page.goto(url)
        expect(page.locator("#ed-status")).to_have_text("待审阅")
        page.wait_for_function("document.querySelector('#shot1 img').naturalWidth === 320")
        page.wait_for_function("document.querySelector('#v').readyState >= 2")
        page.locator("#vplay").click()
        page.wait_for_function("document.querySelector('#v').currentTime > 0.25")

        fresh = browser.new_page()
        fresh.on("pageerror", lambda error: errors.append(str(error)))
        fresh.goto(url)
        fresh.wait_for_url(f"{server.url}/index.html?open_edit={edit_id}")
        log_in(fresh)
        fresh.wait_for_url(url)
        expect(fresh.locator("#ed-status")).to_have_text("待审阅")
        fresh.wait_for_function("document.querySelector('#v').readyState >= 2")

        other = browser.new_page()
        other.goto(server.url + "/index.html?open_edit=%2F%2Fexample.invalid")
        log_in(other)
        expect(other.locator("#home")).to_be_visible()
        assert other.url.startswith(server.url + "/index.html")
        assert not errors, errors
        browser.close()
    print("PASS: checked draft, media retry, same-origin login return, and real Edge video playback")


def log_in(page):
    page.locator("#lg-user").fill(OWNER_NAME)
    page.locator("#lg-pass").fill(OWNER_PW)
    page.locator("#login-form button[type=submit]").click()


def find_opencode():
    cli = os.environ.get("OPENCODE_CLI") or shutil.which("opencode") or shutil.which("opencode-cli")
    if not cli and sys.platform == "win32":
        desktop_cli = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/ai.opencode.desktop/resources/opencode-cli.exe"
        if desktop_cli.is_file():
            cli = str(desktop_cli)
    if not cli:
        raise AssertionError("Set OPENCODE_CLI to the OpenCode V2 executable")
    return cli


def check_plugin(server, _data):
    cli = find_opencode()
    with tempfile.TemporaryDirectory(prefix="sbw-opencode-") as scratch:
        base = Path(scratch)
        location = base / "location"
        location.mkdir()
        # The installed package is outside the media workspace. Its Python
        # runtime must still start from the package and use the location's cwd.
        with ZipFile(build(base / "plugin.zip")) as archive:
            archive.extractall(base / "installed")
        plugin = base / "installed" / PACKAGE
        probe = location / ".opencode/plugins/catalog-probe"
        probe.mkdir(parents=True)
        (probe / "index.js").write_text(PROBE, encoding="utf-8")
        package_path = Path(os.path.relpath(plugin, location)).as_posix()
        (location / "opencode.json").write_text(json.dumps({"plugins": [package_path]}), encoding="utf-8")
        password = secrets.token_urlsafe(20)
        env = {**os.environ, "SBW_SERVER": server.url, "SBW_TOKEN": server.token,
               "SBW_PYTHON": sys.executable, "OPENCODE_PASSWORD": password}
        for kind in ("CONFIG", "DATA", "STATE", "CACHE"):
            env[f"XDG_{kind}_HOME"] = str(base / kind.lower())
        port = free_port()
        origin = f"http://127.0.0.1:{port}"
        query = urlencode({"location[directory]": str(location)})
        basic = base64.b64encode(f"opencode:{password}".encode()).decode()

        def api(path):
            request = Request(f"{origin}/api/{path}?{query}", headers={"Authorization": f"Basic {basic}"})
            with urlopen(request, timeout=10) as response:
                return json.load(response)

        log_path = base / "opencode.log"
        with log_path.open("w", encoding="utf-8") as logs:
            process = subprocess.Popen([cli, "serve", "--hostname", "127.0.0.1", "--port", str(port),
                                        "--log-level", "debug"], cwd=location, env=env, stdout=logs, stderr=logs)
            try:
                for _ in range(50):
                    try:
                        api("info")
                        break
                    except URLError:
                        if process.poll() is not None:
                            break
                        time.sleep(0.2)
                expected = {f"storyboard_{name}" for name in NAMES}
                report = location / "catalog-evidence.json"
                observed = None
                deadline = time.monotonic() + 40
                while time.monotonic() < deadline:
                    plugins = api("plugin")["data"]
                    if report.is_file():
                        observed = json.loads(report.read_text(encoding="utf-8"))
                        if observed["connected"] and observed["skill"] and set(observed["tools"]) == expected:
                            break
                    time.sleep(0.25)
                else:
                    relevant = [plugin for plugin in plugins if "storyboard" in json.dumps(plugin)]
                    raise AssertionError(f"Packaged plugin missing expected registry entries: {observed}; {relevant}")
            except (AssertionError, URLError) as exc:
                detail = log_path.read_text(encoding="utf-8", errors="replace")
                detail = "\n".join(line for line in detail.splitlines()
                                   if re.search(r"storyboard|error|plugin", line, re.I))[-6500:]
                raise AssertionError((str(exc) + "\n" + detail).replace(server.token, "[redacted]")
                                     .replace(password, "[redacted]")) from None
            finally:
                if process.poll() is None:
                    process.terminate()
                process.wait(timeout=10)
        print("PASS: OpenCode connected the extracted MCP and discovered its skill and seven tools")
        print(json.dumps(observed, sort_keys=True))


# A test-only observer for OpenCode's actual registry; it does not register
# any MCP servers, tools, or skills of its own.
PROBE = r"""
import { rename, writeFile } from "node:fs/promises"
import { join } from "node:path"

export default {
  id: "storyboard-catalog-probe",
  setup(ctx) {
    const file = join(ctx.location.directory, "catalog-evidence.json")
    let closed = false
    let timer
    async function observe() {
      try {
        const [mcp, tools, skills] = await Promise.all([ctx.mcp.list(), ctx.tool.list(), ctx.skill.list()])
        await writeFile(file + ".tmp", JSON.stringify({
          connected: mcp.data.some(s => s.name === "storyboard" && s.status.status === "connected"),
          tools: tools.map(tool => tool.id).filter(id => id.startsWith("storyboard_")).sort(),
          skill: skills.data.some(s => s.id === "storyboard-workflow"),
        }))
        await rename(file + ".tmp", file)
      } finally {
        if (!closed) timer = setTimeout(() => void observe().catch(console.error), 500)
      }
    }
    timer = setTimeout(() => void observe().catch(console.error), 500)
    return () => { closed = true; clearTimeout(timer) }
  },
}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plugin", action="store_true")
    mode.add_argument("--fixture", type=Path, help="Write only the synthetic browser-playable proof fixture")
    args = parser.parse_args()
    if args.fixture:
        with sync_playwright() as playwright:
            with playwright.chromium.launch(channel="msedge", headless=True) as browser:
                make_fixture(args.fixture, browser)
        print(args.fixture)
    else:
        with_server(check_plugin if args.plugin else verify_workflow)
