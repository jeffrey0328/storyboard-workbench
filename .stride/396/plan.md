# 第 15 项（396）：Agent 通过 MCP 修改镜头起止秒数

Jeffrey 改了本项范围：暂缓网页手改和撤销。不要合入旧 PR #22；当前分支从其未合入的主干开始。只做本项，不部署、不动现有 stash、不推进第 16 项。

## 实现决定

1. 新建 `tools/sbw_mcp.py`，使用 Python 标准库实现 MCP 的 UTF-8、逐行 JSON-RPC stdio 传输。支持经典 `initialize`（`2025-11-25`、`2025-06-18`、`2025-03-26`）、`notifications/initialized`、`ping`、`tools/list`、`tools/call`；未知方法返回 JSON-RPC 错误，通知不回复，标准输出只写 MCP 消息。不用另开网络端口，不修改用户当前 OpenCode 配置。按官方 MCP stdio 与 OpenCode V2 文档，在 `server/README.md` 说明如何用 `type: local`、`protocol: legacy`、`command: ["python","tools/sbw_mcp.py"]` 接入。沿用 `SBW_SERVER` 和 `tools/sbw.py` 的 Agent 口令来源；配置示例用占位或环境变量，不硬编码口令。HTTP 连接失败和后台拒绝要返回 MCP 的 `isError` 与可读原因，不能让进程退出，也不回显口令。
2. MCP 只提供 `list_storyboards`（无参数，返回后台 `edits` 列表）、`get_storyboard`（`edit_id`，返回完整剪辑详情）、`update_shot_timing`（`edit_id`、0 起 `shot_index`、`shot_id`、`expected_start`、`expected_end`、`start`、`end`）。先读剪辑确认目标索引、镜头编号和已有起止，再使用修改工具。写入校验非空合法剪辑编号、非负整数索引、有效镜头编号和有限数字；结果用 JSON 文本或结构化内容带回最新剪辑数据。复用现有真实 API 和服务器校验，禁止 Agent 走文件直写或靠浏览器操作。后台 HTTP 仍使用现有 Bearer 口令。
3. 在 `server/app.py` 已有 `PUT /api/edits/<id>/shots/<n>` 的权限中加入 `agent`，保留已有主人 API 兼容性，受邀者和匿名仍不可写。MCP 写入附 `X-SBW-Expected-Shot`，内容是 URL 编码的 JSON `[shot_id,expected_start,expected_end]`；服务端校验请求中的版本与当前目标镜头一致，否则返回 409 和中文原因（先重新读取）。旧 PR `2fe75af` 的服务端持锁校验和上传写锁可参考并按需复用，勿带入网页编辑实现。校验与保存用同一写锁，拒绝时不更新文件或日期；成功只改指定镜头的 `s/e`，保留原状态、其他镜头、字幕、卡片、音效和视频。
4. HTTP 分镜页移除主人电脑的禁用版时间输入、撤销按钮及其说明，只显示时间文字（必要时改 `cards.js`、`edit.js`、`edit.html`、`edit.css`）；保持时间线、播放、定位、意见和其他已验收操作。`file://` 旧原型与离线回归留存。不要改主页或上线部署。
5. 更新 `DEVLOG.md`、`server/README.md` 与 `docs/usage-and-ui.md` 中本项结论。旧服务端回归中的「合法 Agent 口令只能被拒」与新范围冲突，应改为无效口令被拒，保留受邀者和匿名被拒及验证原内容的断言。

## 验证与交付

运行 `python <stride-toolbox>/scripts/run_checks.py .stride/396`：用 MCP 实际 stdio 初始化、列工具、读取并写入临时后台，查证拒绝和无副作用；用 Headless Edge 看真实服务的只读分镜，以及 MCP 修改后刷新显示的新时间。另跑 `python .stride/toolbox/check_shots.py reject` 和 `python .stride/toolbox/check_ui.py regress`。核对 OpenCode V2 能识别该本地 MCP 的配置，不把机器启动路径或凭据写进仓库。实现后提交、推送本任务分支并开指向 `main` 的 PR，用中文报告可复核的产品行为；调度对话负责自动验收和合并。
