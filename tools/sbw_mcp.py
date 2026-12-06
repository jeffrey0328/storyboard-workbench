"""Expose storyboard reads and a guarded shot timing update over MCP stdio."""

import http.client
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from sbw import EDIT_ID_RE, resolve_token


PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
EDIT_ID = {"type": "string", "pattern": EDIT_ID_RE.pattern}
TIMING_FIELDS = ("expected_start", "expected_end", "start", "end")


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
    )
}


class ToolError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Do not forward the Agent credential if the backend redirects.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_backend(path, payload=None, expected=None):
    server = os.environ.get("SBW_SERVER", "").strip().rstrip("/")
    try:
        url = urllib.parse.urlsplit(server)
        if url.scheme not in ("http", "https") or not url.hostname or url.query or url.fragment:
            raise ToolError("请在 SBW_SERVER 中设置有效的后台 HTTP(S) 地址。")
        token = resolve_token()
        if not token:
            raise ToolError("未找到 Agent 口令，请设置 SBW_TOKEN 或 SBW_TOKEN_FILE。")
        headers = {"Authorization": "Bearer " + token}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            headers["X-SBW-Expected-Shot"] = urllib.parse.quote(json.dumps(expected))
            data = json.dumps(payload, allow_nan=False).encode("utf-8")
        req = urllib.request.Request(server + path, data=data, headers=headers,
                                     method="GET" if data is None else "PUT")
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=15) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = None
        with exc:
            try:
                error = json.loads(exc.read(4096))
                if isinstance(error, dict) and isinstance(error.get("error"), str):
                    detail = error["error"].replace(token, "[已隐藏]")
            except (ValueError, OSError, http.client.HTTPException):
                pass
        raise ToolError(f"后台拒绝请求（HTTP {exc.code}）" + (f"：{detail}" if detail else "。")) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise ToolError("无法连接分镜后台，请检查 SBW_SERVER、Agent 口令和网络。") from None
    try:
        return json.dumps(json.loads(raw), ensure_ascii=False, allow_nan=False)
    except ValueError:
        raise ToolError("分镜后台没有返回有效的 JSON。") from None


def call_tool(name, args):
    if not isinstance(name, str) or name not in TOOLS:
        raise ToolError("找不到此工具。")
    required = TOOLS[name]["inputSchema"]["required"]
    if not isinstance(args, dict) or args.keys() != set(required):
        raise ToolError("工具参数不合法：请提供 " + ("、".join(required) or "空参数") + "。")
    if name == "list_storyboards":
        return request_backend("/api/edits")
    edit_id = args["edit_id"]
    if not isinstance(edit_id, str) or not EDIT_ID_RE.fullmatch(edit_id):
        raise ToolError("剪辑编号不合法。")
    path = f"/api/edits/{edit_id}"
    if name == "get_storyboard":
        return request_backend(path)

    index, shot_id = args["shot_index"], args["shot_id"]
    if type(index) is not int or index < 0:
        raise ToolError("镜头下标必须是从 0 开始的整数。")
    if type(shot_id) is not int or shot_id < 1:
        raise ToolError("镜头编号必须是正整数。")
    for field in TIMING_FIELDS:
        value = args[field]
        if not (type(value) is int or (type(value) is float and math.isfinite(value))):
            raise ToolError(f"{field} 必须是有限数字。")
    return request_backend(f"{path}/shots/{index}", {"s": args["start"], "e": args["end"]},
                           [shot_id, args["expected_start"], args["expected_end"]])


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
            text = call_tool(params.get("name"), params.get("arguments", {}))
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
