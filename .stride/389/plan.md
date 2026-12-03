# 交接单：任务 389（04 实现后台骨架与 Agent 上传剪辑）

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

一个常驻的后台程序：剪辑数据和媒体存在一个数据文件夹里，对外提供剪辑列表、单条剪辑内容和媒体文件（视频支持拖进度）。Agent 用一条命令把本机 `edits/<id>/` 整条上传，同名重传即更新。换服务器只需拷走程序和数据文件夹。

## 依据

- 拆分前的决定 T1（Python 3 标准库、SQLite、每条剪辑一个 JSON 加媒体、数据文件夹路径由环境变量给）、T3（Agent 用一个命令行脚本和后台交互）、T7（状态与日期字段沿用阶段 1）。
- 本机剪辑格式见 `edits/README.md`：`edits/<id>/edit.js` 设置 `window.EDIT`，`edits/index.js` 设置 `window.EDITS`。两者都是 JavaScript，不是 JSON。

## 路径

- 新建 `server/app.py`：后台程序。
- 新建 `tools/sbw.py`：Agent 命令行脚本。
- 新建 `server/README.md`：一段英文说明怎么启动、数据文件夹里有什么、怎么搬迁。
- 不改 `index.html`、`edit.html`、`home.js`、`edits/` 下的任何文件。

## 步骤

1. **后台程序** `server/app.py`，只用 Python 标准库（`http.server.ThreadingHTTPServer`、`sqlite3`、`json` 等），不装任何包。
   - 启动：`python server/app.py [--data DIR] [--host 127.0.0.1] [--port 8790]`。没给 `--data` 时读环境变量 `SBW_DATA_DIR`；两者都没有就打印中文错误并退出（返回码非 0）。数据文件夹不存在时自动创建。
   - 数据文件夹内容（只用相对路径，整体拷走即可搬迁）：`sbw.db`（SQLite），`edits/<id>/edit.json`（剪辑内容），`edits/<id>/media/<相对路径>`（视频、截图）。
   - `sbw.db` 建表 `edits`：`id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT, created TEXT, updated TEXT, pinned INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0`。启动时 `CREATE TABLE IF NOT EXISTS`。
   - 剪辑 id 只允许 `^[a-z0-9][a-z0-9-]{0,63}$`，不符合返回 400 `{"error": "剪辑编号不合法"}`。
   - 所有 JSON 响应 `Content-Type: application/json; charset=utf-8`，`ensure_ascii=False`。
2. **接口**（本任务不做登录，05 再加）：
   - `GET /api/edits` → `{"edits": [{"id","title","status","created","updated","duration","shot_count"}]}`。`duration` 取 `edit.json` 的 `D`，`shot_count` 取 `shots` 的长度；还没有内容时分别为 `null` 和 `0`。排序：`updated` 新的在前，相同按 `id`。
   - `GET /api/edits/<id>` → `{"id","title","status","created","updated","edit": <edit.json 原样>}`；不存在返回 404 `{"error": "找不到这条剪辑"}`。
   - `PUT /api/edits/<id>/data`，请求体 JSON `{"title", "status", "created", "updated", "edit": {...}}`：`title` 必填（缺省时用 `edit.title`）；其余字段缺省时，已存在的剪辑保留原值，新剪辑 `status` 用 `规划中`、`created` 和 `updated` 用当天（`YYYY-MM-DD`，本地时区）。存在即更新（`INSERT ... ON CONFLICT(id) DO UPDATE`），`edit.json` 整体覆盖（先写临时文件再改名）。返回 200 和该剪辑的 `GET /api/edits/<id>` 结果。
   - `PUT /api/edits/<id>/media/<相对路径>`，请求体是文件原始字节：按 `Content-Length` 分块写到临时文件再改名到 `edits/<id>/media/<相对路径>`，中间目录自动建。剪辑必须已存在，否则 404。返回 200 `{"ok": true, "size": 字节数}`。
   - `GET /media/<id>/<相对路径>`：返回媒体文件。按扩展名给 `Content-Type`（`.mp4` video/mp4、`.jpg`/`.jpeg` image/jpeg、`.png` image/png、`.wav` audio/wav、其他 application/octet-stream），带 `Accept-Ranges: bytes`。支持单段 `Range: bytes=a-b` 与 `bytes=a-`，返回 206 和 `Content-Range: bytes a-b/总长`；范围不合法返回 416。文件分块读写，不整读进内存。
   - 路径安全：先对 URL 路径做 `urllib.parse.unquote`，把 `\` 当 `/`，拒绝含 `..` 段、空段或以 `/` 开头的相对路径；再用 `os.path.realpath` 确认最终路径在 `edits/<id>/media/` 之内，否则 404。媒体上传用同样的检查。
   - 其他路径 404 `{"error": "找不到"}`。
3. **Agent 命令行** `tools/sbw.py`，只用 Python 标准库：
   - `python tools/sbw.py --server URL push <剪辑文件夹>`。`--server` 缺省读环境变量 `SBW_SERVER`。
   - 读取 `edit.js`：调用本机 `node`，用 `vm` 在只有 `window` 对象的沙箱里执行该文件，输出 `JSON.stringify(window.EDIT)`（与 `.stride/toolbox/check_server.py` 里的做法一样）。剪辑 id 取文件夹名。
   - 若剪辑文件夹的上级目录有 `index.js`，用同样方法读 `window.EDITS`，找到同 id 的条目，带上它的 `title`、`status`、`created`、`updated`；没有就只传 `edit`。
   - 先 `PUT .../data`，再逐个 `PUT .../media/...` 上传：`EDIT.video` 指定的视频，以及 `frames/` 下被 `shots[].frames` 引用的截图（文件名 `frames/<名字>.jpg`）。文件不存在就报中文错误并以非 0 退出。
   - 上传大文件用流式读写（分块），不整读进内存。打印每个文件和字节数，最后打印 `完成`。
4. 写 `server/README.md`（英文，十行以内）。
5. 在 `DEVLOG.md` 最前面加一条（中文：改了什么 / 为何 / 涉及）。

## 限制

- 不做登录、角色、意见、审阅、整理剪辑和改镜头（任务 05–09）。
- 不改现有页面，不让后台托管页面（任务 10 做）。
- 不部署到线上，不提交任何视频、截图或数据文件夹到 Git。
- 不引入任何第三方包。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/389
```

检查会在临时数据文件夹里启动后台，用本机样片 `edits/ai-talk-sample` 上传并核对。四项都要通过。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准，用中文写结论（每条标准验证了什么、看到了什么），登记产出（`server/` 与 `tools/sbw.py` 所在目录），提交验收。
