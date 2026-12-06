"""Expose the storyboard creation and review workflow over MCP stdio."""

import http.client
import json
import math
import os
from pathlib import Path
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request

from sbw import EDIT_ID_RE, resolve_token


PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
EDIT_ID = {"type": "string", "pattern": EDIT_ID_RE.pattern}
TIMING_FIELDS = ("expected_start", "expected_end", "start", "end")
TEXT = {"type": "string", "minLength": 1}
WORKFLOW = {"X-SBW-Storyboard-Workflow": "1"}


def tool(name, description, properties):
    return {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False,
        },
    }


TOOLS = {
    entry["name"]: entry for entry in (
        tool("list_storyboards", "列出未归档的剪辑及其编号。", {}),
        tool("get_storyboard", "读取完整剪辑。修改前请用此工具确认 edit.shots 中的下标、id、s 和 e。",
             {"edit_id": EDIT_ID}),
        tool("update_shot_timing", "只修改一镜的起止秒数。传入从 0 开始的下标，以及刚读到的镜头 id 和起止秒数。"
             "如果镜头已变化，请重新读取再决定是否修改。",
             {"edit_id": EDIT_ID, "shot_index": {"type": "integer", "minimum": 0},
              "shot_id": {"type": "integer", "minimum": 1},
              **{field: {"type": "number"} for field in TIMING_FIELDS}}),
        tool("create_storyboard", "按名字新建规划中的空剪辑，返回服务器生成的剪辑编号。",
             {"title": TEXT}),
        tool("save_storyboard", "为已有剪辑保存完整分镜资料，不改变审阅状态或上传媒体。",
             {"edit_id": EDIT_ID, "edit": {"type": "object",
              "description": "工作台分镜资料：title、D、ratio、video、shots、cards、subs、cuts、SFX、sfx。"}}),
        tool("upload_storyboard_media", "上传工作区里准备好的一个视频或截图；失败可用同一剪辑和远端路径重传。",
             {"edit_id": EDIT_ID, "local_path": TEXT, "media_path": TEXT}),
        tool("submit_storyboard", "资料、视频及引用的截图齐全后提交审阅，返回对应分镜页链接。",
             {"edit_id": EDIT_ID}),
    )
}


class ToolError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Do not forward the Agent credential if the backend redirects.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def backend_url():
    server = os.environ.get("SBW_SERVER", "").strip().rstrip("/")
    try:
        url = urllib.parse.urlsplit(server)
        if (url.scheme in ("http", "https") and url.hostname and not url.username
                and url.password is None and not url.query and not url.fragment):
            return server
    except ValueError:
        pass
    raise ToolError("请在 SBW_SERVER 中设置有效的后台 HTTP(S) 地址。")


def request_backend(path, *, method="GET", payload=None, data=None, headers=None, timeout=15):
    try:
        server = backend_url()
        token = resolve_token()
        if not token:
            raise ToolError("未找到 Agent 口令，请设置 SBW_TOKEN 或 SBW_TOKEN_FILE。")
        headers = {**(headers or {}), "Authorization": "Bearer " + token}
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, allow_nan=False).encode("utf-8")
        req = urllib.request.Request(server + path, data=data, headers=headers, method=method)
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = None
        with exc:
            try:
                error = json.loads(exc.read(4096))
                if isinstance(error, dict) and isinstance(error.get("error"), str):
                    detail = error["error"].replace(token, "[已隐藏]")
            except (ValueError, OSError, RecursionError, http.client.HTTPException):
                pass
        raise ToolError(f"后台拒绝请求（HTTP {exc.code}）" + (f"：{detail}" if detail else "。")) from None
    except (OSError, ValueError, RecursionError, http.client.HTTPException):
        raise ToolError("无法连接分镜后台，请检查 SBW_SERVER、Agent 口令和网络。") from None
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        raise ToolError("分镜后台没有返回有效的 JSON。") from None


def upload_media(path, local_path, media_path):
    if not isinstance(media_path, str) or not media_path.lower().endswith((".mp4", ".webm", ".jpg", ".jpeg", ".png")):
        raise ToolError("远端路径须是剪辑内的 MP4、WebM、JPEG 或 PNG 文件。")
    parts = media_path.split("/")
    if (any(c in '\\:*?"<>|' or ord(c) < 32 for c in media_path)
            or any(not part or part.endswith((".", " ")) for part in parts)):
        raise ToolError("远端媒体路径不合法。")
    if not isinstance(local_path, str) or not local_path.strip():
        raise ToolError("请提供工作区内的本地媒体文件。")
    try:
        workspace = Path.cwd().resolve()
        source = (workspace / local_path).resolve(strict=True)
        if not source.is_relative_to(workspace) or not source.is_file():
            raise ToolError("只能上传工作区内的普通文件。")
        local_format = source.suffix.lower().replace(".jpeg", ".jpg")
        remote_format = Path(media_path).suffix.lower().replace(".jpeg", ".jpg")
        if local_format != remote_format:
            raise ToolError("本地媒体与远端路径的文件类型必须一致。")
        with source.open("rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or not info.st_size:
                raise ToolError("请提供非空的普通媒体文件。")
            remote = "/".join(urllib.parse.quote(part, safe="") for part in parts)
            return request_backend(f"{path}/media/{remote}", method="PUT", data=stream,
                                   headers={"Content-Type": "application/octet-stream",
                                            "Content-Length": str(info.st_size)}, timeout=600)
    except (OSError, ValueError, RuntimeError):
        raise ToolError("无法读取本地媒体，请检查路径和文件权限。") from None


def call_tool(name, args):
    if not isinstance(name, str) or name not in TOOLS:
        raise ToolError("找不到此工具。")
    required = TOOLS[name]["inputSchema"]["required"]
    if not isinstance(args, dict) or args.keys() != set(required):
        raise ToolError("工具参数不合法：请提供 " + ("、".join(required) or "空参数") + "。")
    if name == "list_storyboards":
        return request_backend("/api/edits")
    if name == "create_storyboard":
        title = args["title"]
        if not isinstance(title, str) or not title.strip():
            raise ToolError("请填剪辑名字。")
        return request_backend("/api/edits", method="POST", payload={"title": title.strip()})
    edit_id = args["edit_id"]
    if not isinstance(edit_id, str) or not EDIT_ID_RE.fullmatch(edit_id):
        raise ToolError("剪辑编号不合法。")
    path = f"/api/edits/{edit_id}"
    if name == "get_storyboard":
        return request_backend(path)
    if name == "save_storyboard":
        if not isinstance(args["edit"], dict):
            raise ToolError("请提供完整的分镜资料对象。")
        return request_backend(path + "/data", method="PUT", payload={"edit": args["edit"]}, headers=WORKFLOW)
    if name == "upload_storyboard_media":
        return upload_media(path, args["local_path"], args["media_path"])
    if name == "submit_storyboard":
        result = request_backend(path + "/submit", method="POST", headers=WORKFLOW)
        if not isinstance(result, dict) or result.get("id") != edit_id or result.get("status") != "待审阅":
            raise ToolError("后台没有确认剪辑已提交，请重新读取剪辑状态。")
        return {**result, "url": f"{backend_url()}/edit.html?{urllib.parse.urlencode({'edit': edit_id})}"}

    index, shot_id = args["shot_index"], args["shot_id"]
    if type(index) is not int or index < 0:
        raise ToolError("镜头下标必须是从 0 开始的整数。")
    if type(shot_id) is not int or shot_id < 1:
        raise ToolError("镜头编号必须是正整数。")
    for field in TIMING_FIELDS:
        value = args[field]
        if not (type(value) is int or (type(value) is float and math.isfinite(value))):
            raise ToolError(f"{field} 必须是有限数字。")
    expected = urllib.parse.quote(json.dumps([shot_id, args["expected_start"], args["expected_end"]]))
    return request_backend(f"{path}/shots/{index}", method="PUT", payload={"s": args["start"], "e": args["end"]},
                           headers={"X-SBW-Expected-Shot": expected})


def dispatch(message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return error_response(None, -32600, "Invalid request")
    method = message.get("method")
    if not isinstance(method, str):
        return error_response(None, -32600, "Invalid request")
    if "id" not in message:
        return None  # Notifications never get a reply.
    request_id = message["id"]
    if type(request_id) not in (int, str):
        return error_response(None, -32600, "Invalid request ID")
    params = message.get("params", {})
    if not isinstance(params, dict):
        return error_response(request_id, -32602, "Invalid params")
    if method == "initialize":
        version = params.get("protocolVersion")
        result = {
            "protocolVersion": version if version in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "storyboard-workbench", "version": "1.0.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": list(TOOLS.values())}
    elif method == "tools/call":
        try:
            data = call_tool(params.get("name"), params.get("arguments", {}))
            try:
                text = json.dumps(data, ensure_ascii=False, allow_nan=False)
            except (ValueError, RecursionError):
                raise ToolError("分镜后台没有返回有效的 JSON。") from None
            result = {"content": [{"type": "text", "text": text}]}
        except ToolError as exc:
            result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    else:
        return error_response(request_id, -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def error_response(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def main():
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            response = error_response(None, -32700, "Parse error")
        else:
            response = dispatch(message)
        if response is not None:
            sys.stdout.buffer.write((json.dumps(response) + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
