"""Agent 命令行：把本机一条剪辑（分镜数据、视频、截图）整条上传到工作台后台，或等待新意见。

用法：python tools/sbw.py [--server URL] push <剪辑文件夹>
      python tools/sbw.py [--server URL] wait [--timeout 秒]
      python tools/sbw.py [--server URL] new --title <名字>
      python tools/sbw.py [--server URL] restore <剪辑编号>
      python tools/sbw.py [--server URL] submit <剪辑编号>
--server 缺省时读环境变量 SBW_SERVER。Agent 口令按优先级取：环境变量 SBW_TOKEN、
SBW_TOKEN_FILE 指向的文件、tools/sbw-token.txt。只用 Python 标准库，读 edit.js 用本机 node。
"""
import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

EDIT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
CHUNK = 64 * 1024
NODE_TEMPLATE = r"""
const fs=require('fs'),vm=require('vm');
const ctx={window:{}};vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);
const v=ctx.window.__VAR__;
process.stdout.write(v===undefined?'null':JSON.stringify(v));
""".replace("__VAR__", "{VAR}")


def die(msg):
    print("错误：" + msg, file=sys.stderr)
    sys.exit(1)


def resolve_token():
    token = (os.environ.get("SBW_TOKEN") or "").strip()
    if token:
        return token
    token_file = os.environ.get("SBW_TOKEN_FILE") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "sbw-token.txt")
    try:
        with open(token_file, "r", encoding="utf-8") as f:
            token = f.readline().strip()
    except OSError:
        token = ""
    if not token:
        die("未找到 Agent 口令：请设置环境变量 SBW_TOKEN 或 SBW_TOKEN_FILE，"
            "或把口令写入 tools/sbw-token.txt")
    return token


def read_window(js_path, var):
    script = NODE_TEMPLATE.replace("{VAR}", var)
    try:
        r = subprocess.run(["node", "-e", script, js_path], capture_output=True)
    except FileNotFoundError:
        die("本机没有 node，无法读取 " + js_path)
    if r.returncode != 0:
        die("读取 %s 失败：%s" % (js_path, r.stderr.decode("utf-8", "replace").strip()[-300:]))
    try:
        return json.loads(r.stdout.decode("utf-8"))
    except ValueError:
        die("读取 %s 失败：输出不是合法 JSON" % js_path)


def put_json(server, token, path, payload):
    url = server + path
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="PUT")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        die("上传 %s 失败：后台返回 %d，%s" % (path, e.code, detail))


def post_json(server, token, path, payload):
    url = server + path
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        die("请求 %s 失败：后台返回 %d，%s" % (path, e.code, detail))


def stream_put_file(server, token, path, local_path):
    size = os.path.getsize(local_path)
    parts = urllib.parse.urlsplit(server)
    if parts.scheme == "https":
        conn = http.client.HTTPSConnection(parts.netloc, timeout=600)
    else:
        conn = http.client.HTTPConnection(parts.netloc, timeout=600)
    try:
        conn.putrequest("PUT", path)
        conn.putheader("Content-Type", "application/octet-stream")
        conn.putheader("Content-Length", str(size))
        conn.putheader("Authorization", "Bearer " + token)
        conn.endheaders()
        with open(local_path, "rb") as f:
            while True:
                buf = f.read(CHUNK)
                if not buf:
                    break
                conn.send(buf)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status != 200:
            die("上传 %s 失败：后台返回 %d，%s"
                % (path, resp.status, body.decode("utf-8", "replace")[:300]))
    except OSError as e:
        die("上传 %s 失败：%s" % (path, e))
    finally:
        conn.close()


def collect_media(edit_path, edit):
    """Return [(relative path, local path)] : the video plus every frame referenced by shots."""
    items = []
    seen = set()
    video = edit.get("video")
    if video:
        rel = str(video).replace("\\", "/").lstrip("/")
        local = os.path.join(edit_path, *rel.split("/"))
        if rel not in seen:
            seen.add(rel)
            items.append((rel, local))
    for shot in edit.get("shots") or []:
        for frame in shot.get("frames") or []:
            if not frame:
                continue
            rel = "frames/%s.jpg" % frame[0]
            if rel in seen:
                continue
            seen.add(rel)
            items.append((rel, os.path.join(edit_path, "frames", "%s.jpg" % frame[0])))
    return items


def push(server, token, folder):
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder):
        die("剪辑文件夹不存在：" + folder)
    edit_id = os.path.basename(folder.rstrip("\\/"))
    if not EDIT_ID_RE.match(edit_id):
        die("剪辑编号不合法（只能用小写字母、数字和连字符，且以字母或数字开头）：" + edit_id)
    edit_js = os.path.join(folder, "edit.js")
    if not os.path.isfile(edit_js):
        die("找不到 " + edit_js)
    edit = read_window(edit_js, "EDIT")
    if edit is None:
        die("%s 没有给出 window.EDIT" % edit_js)
    payload = {"edit": edit}
    index_js = os.path.join(os.path.dirname(folder), "index.js")
    if os.path.isfile(index_js):
        entries = read_window(index_js, "EDITS") or []
        entry = next((e for e in entries if isinstance(e, dict) and e.get("id") == edit_id), None)
        if entry:
            for key in ("title", "status", "created", "updated"):
                if entry.get(key):
                    payload[key] = entry[key]
    media = collect_media(folder, edit)
    missing = [local for _, local in media if not os.path.isfile(local)]
    if missing:
        die("以下文件不存在：" + "、".join(missing))
    print("上传剪辑 %s 的分镜数据" % edit_id)
    result = put_json(server, token, "/api/edits/%s/data" % edit_id, payload)
    if result.get("id") != edit_id:
        die("后台返回的剪辑编号不一致")
    for rel, local in media:
        stream_put_file(server, token, "/api/edits/%s/media/%s" % (edit_id, rel), local)
        print("%s %d 字节" % (rel, os.path.getsize(local)))
    print("完成")


def fetch_wait_batch(server, token):
    req = urllib.request.Request(server + "/api/comments/wait?timeout=25", method="GET")
    req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        die("等待意见失败：后台返回 %d，%s" % (e.code, detail))
    except OSError as e:
        die("等待意见失败：%s" % e)


def wait(server, token, total):
    start = time.monotonic()
    while True:
        comments = fetch_wait_batch(server, token).get("comments") or []
        if comments:
            for c in comments:
                print("《%s》（%s）镜头 %s｜%s：%s"
                      % (c.get("title"), c.get("edit_id"), c.get("shot"),
                         c.get("author"), c.get("text")))
            return
        if total is not None and time.monotonic() - start >= total:
            print("没有新意见")
            return


def new_edit(server, token, title):
    result = post_json(server, token, "/api/edits", {"title": title})
    edit_id = result.get("id")
    if not edit_id:
        die("后台返回的新剪辑编号为空")
    print(edit_id)


def restore_edit(server, token, edit_id):
    post_json(server, token, "/api/edits/%s/restore" % urllib.parse.quote(edit_id), {})
    print("已找回剪辑 %s" % edit_id)


def submit_edit(server, token, edit_id):
    post_json(server, token, "/api/edits/%s/submit" % urllib.parse.quote(edit_id), {})
    print("已提交剪辑 %s，现在是待审阅" % edit_id)


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="分镜工作台上传工具")
    ap.add_argument("--server", help="后台地址，缺省读环境变量 SBW_SERVER")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_push = sub.add_parser("push", help="上传一条剪辑")
    p_push.add_argument("folder", help="剪辑文件夹（edits/<id>）")
    p_wait = sub.add_parser("wait", help="等待新意见：有新意见立刻打印并退出")
    p_wait.add_argument("--timeout", type=float, help="最长等待秒数，超时打印没有新意见；缺省一直等")
    p_new = sub.add_parser("new", help="只填名字新建一条规划中的空剪辑，成功只打印新剪辑编号")
    p_new.add_argument("--title", required=True, help="剪辑名字")
    p_restore = sub.add_parser("restore", help="找回一条已归档的剪辑")
    p_restore.add_argument("edit_id", help="剪辑编号")
    p_submit = sub.add_parser("submit", help="再次提交一条剪辑，置为待审阅")
    p_submit.add_argument("edit_id", help="剪辑编号")
    args = ap.parse_args()
    server = (args.server or os.environ.get("SBW_SERVER") or "").rstrip("/")
    if not server:
        die("未指定后台地址，请用 --server 指定，或设置环境变量 SBW_SERVER")
    token = resolve_token()
    if args.cmd == "push":
        push(server, token, args.folder)
    elif args.cmd == "wait":
        wait(server, token, args.timeout)
    elif args.cmd == "new":
        new_edit(server, token, args.title)
    elif args.cmd == "restore":
        restore_edit(server, token, args.edit_id)
    elif args.cmd == "submit":
        submit_edit(server, token, args.edit_id)


if __name__ == "__main__":
    main()
