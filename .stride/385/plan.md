# 交接单：任务 385（实现意见送达与处理状态（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

给后台加镜头意见：登录的人（主人、受邀者）在一条剪辑的某个镜头上写意见，先存成草稿；网页用法点「发送意见」一次发出自己在这条剪辑的全部草稿，侧边栏用法保存即发送。已发送的意见任何登录者（含 Agent）都能读到，带写的人。Agent 用命令挂一条等待：有新意见立刻结束并列出剪辑名、镜头、写的人和内容；已送达的意见不重复唤醒。Agent 把每条已发送意见标成待处理、已处理或需要你回答（可附一句问题）。只做后台与命令，页面接入由任务 393 负责。

## 依据

- `docs/usage-and-ui.md`：D2（意见对所有登录者可见，各带写的人）、T3（Agent 用一个命令行脚本交互：等新意见的命令阻塞、打印意见后退出，由此唤醒后台挂起的 Agent；标状态可带问题）、T4（侧边栏 `?panel=1` 保存即发送；平时草稿到「发送意见」一次发出该剪辑全部草稿）、T1（只用 Python 标准库，SQLite 存意见与状态）。
- 任务 384 产出（已验收，代码在当前分支）：`server/app.py` 的 Store、认证门 `gate()`、权限表 `PERMISSIONS`、`resolve_identity()`（Agent 口令→`{"role":"agent","name":口令名}`；会话→`{"role","name","user_id"}`）；`tools/sbw.py` 的 `resolve_token()`、`--server`/`SBW_SERVER` 约定。384 交接单约定：意见端点路径由本单登记入权限表，受邀者要能写意见。
- 任务 389 产出：`edits` 表与 `edit_exists()`、`EDIT_ID_RE` 校验、`send_json`（`ensure_ascii=False`）、错误文案风格。
- 本单定的技术细节（执行者照做，不再选择）：
  - 草稿只有写的人自己看得到；已发送意见所有登录者可见。Agent 不写意见（写入口只放行 owner、invited），只读、等待、标状态。
  - 每人每条剪辑每个镜头至多一条草稿：重复保存同一镜头即改写该草稿；保存空文本即删除该镜头自己的草稿。
  - 镜头编号是非负整数，后台不校验它是否在镜头范围内（页面负责）。
  - 处理状态直接存中文：`待处理`／`已处理`／`需要你回答`，与剪辑状态存中文一致。
  - 送达游标存服务器端、按 Agent 口令区分：同一口令的意见只送达一次，换机器重挂也不重复；不同口令互不影响。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `tools/sbw.py` |
| 修改 | `server/README.md` |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/385/checks.json`、本文件、`.stride/384/`、`.stride/389/`、`index.html`、`edit.html`、`home.js`、`edits/` 下任何文件 |

## 步骤

1. **新表**（`Store.__init__`，`CREATE TABLE IF NOT EXISTS`；时间一律 INTEGER epoch 秒）：
   - `comments(id INTEGER PRIMARY KEY AUTOINCREMENT, edit_id TEXT NOT NULL, shot INTEGER NOT NULL, text TEXT NOT NULL, user_id INTEGER NOT NULL, author TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'draft', status TEXT, question TEXT, created INTEGER NOT NULL, sent_at INTEGER)`。`state` 取 `draft`/`sent`；`author` 存写入时的显示名；草稿的 `status`/`question`/`sent_at` 为 NULL，发送时 `status='待处理'`、`sent_at=now`。
   - 部分唯一索引：`CREATE UNIQUE INDEX IF NOT EXISTS idx_comments_draft ON comments(user_id, edit_id, shot) WHERE state='draft'`。
   - `comment_cursors(token_hash TEXT PRIMARY KEY, last_id INTEGER NOT NULL DEFAULT 0, updated INTEGER)`。
2. **权限表登记**（追加到 `PERMISSIONS` 末尾即可，与现有模式无重叠；这就是 384 留给本单登记的意见端点）：

   | 方法 | 路径模式 | 允许角色 |
   |------|----------|----------|
   | GET | `/api/edits/*/comments` | owner, invited, agent |
   | POST | `/api/edits/*/comments` | owner, invited |
   | POST | `/api/edits/*/comments/send` | owner, invited |
   | PATCH | `/api/edits/*/comments/*` | agent |
   | GET | `/api/comments/wait` | agent |

   路由里沿用现有校验：剪辑编号不合 `EDIT_ID_RE`→400 `{"error":"剪辑编号不合法"}`；剪辑不存在→404 `{"error":"找不到这条剪辑"}`。
3. **写意见** `POST /api/edits/<id>/comments`，体 `{"shot","text","send"}`（`send` 可缺省）：
   - `shot` 必须是整数（排除布尔）且 ≥0，否则 400 `{"error":"镜头编号不合法"}`；`text` 必须是字符串，否则 400 `{"error":"请写意见内容"}`。
   - `text` 去空白后为空：删除调用者在该剪辑该镜头的草稿（没有则无操作），200 `{"comment":null}`。
   - 否则 upsert 草稿：已有同镜头草稿就改写 `text`（`created` 不变），没有就新建（`user_id` 取 `self.identity["user_id"]`，`author` 取 `self.identity["name"]`）。
   - `send` 为真：保存后立刻把这条草稿置为已发送（`state='sent'`、`status='待处理'`、`sent_at=now`）——侧边栏保存即发送走这里。
   - 200 `{"comment":<意见对象>}`。意见对象：`{"id","edit_id","shot","text","author","state","status","question","created","sent_at"}`。
4. **发送全部草稿** `POST /api/edits/<id>/comments/send`（体可空）：把调用者在该剪辑的全部草稿置为已发送（同上），200 `{"sent":<条数>,"comments":[<意见对象>...]}`；没有草稿回 `{"sent":0,"comments":[]}`。只发自己的草稿。
5. **读意见** `GET /api/edits/<id>/comments`：200 `{"comments":[...]}`，按 `id` 升序；内容＝该剪辑全部已发送意见＋调用者自己的草稿。Agent 没有草稿，只见已发送。
6. **标状态** `PATCH /api/edits/<id>/comments/<意见id>`（仅 agent 过门），体 `{"status","question"}`：
   - `status` 必须是 `待处理`／`已处理`／`需要你回答` 之一，否则 400 `{"error":"状态不合法"}`。
   - 意见 id 非数字、不存在、不属于该剪辑→404 `{"error":"找不到这条意见"}`；意见还是草稿→400 `{"error":"草稿不能标状态"}`。
   - `question` 只在 `status='需要你回答'` 时保留（须为字符串，去空白；空或非字符串置 NULL）；其他状态一律清空 `question`。
   - 200 `{"comment":<更新后的意见对象>}`。
7. **等待命令的服务端** `GET /api/comments/wait?timeout=<秒>`（仅 agent）：
   - `timeout` 缺省 25， clamp 到 1–60，解析失败按缺省。
   - 取本口令的游标（`token_hash` 从 `Authorization` 头重算，`resolve_identity` 已验过口令；无记录按 0）。循环：查 `state='sent' AND id>游标` 的意见（按 id 升序，联 `edits` 表取标题，缺标题用 edit_id），有就把游标推进到本批最大 id（`INSERT ... ON CONFLICT(token_hash) DO UPDATE`）并返回；没有就 `time.sleep(0.5)`，到点返回空批。
   - 200 `{"comments":[{"id","edit_id","title","shot","author","text","sent_at"}...],"cursor":<新游标>}`。空批时 `cursor` 为当前游标。
   - 只有新发送的意见会唤醒；标状态、写草稿都不唤醒。
8. **`tools/sbw.py` 加 `wait` 子命令**：`python tools/sbw.py [--server URL] wait [--timeout <秒>]`。口令与地址沿用 `resolve_token()`/`SBW_SERVER` 现有约定。
   - 循环请求 `/api/comments/wait?timeout=25`（HTTP 超时 35 秒），带 Bearer 口令。返回非空批：每条打印一行后退出码 0；行格式固定 `《<剪辑名>》（<edit_id>）镜头 <shot>｜<作者>：<内容>`。
   - 空批：给了 `--timeout` 且总时长已到→打印「没有新意见」退出码 0；否则继续等（缺省一直等）。等待期间不向 stdout 打印任何东西。
   - HTTP 错误沿用 `die()` 风格（中文错误、退出码非 0，错误里带状态码）。
9. **`server/README.md`**：补英文说明（意见端点一览、草稿/发送两种用法、wait 命令与游标语义），保持简短。
10. **`DEVLOG.md`**：最前面加一条中文记录（改了什么／为何／涉及）。

## 限制

- 不做页面接入（任务 393）；不改现有页面与 `edits/`；不托管页面。
- 不做镜头状态标记（D3 已暂缓）；不做意见的删除（除草稿清空）、修改已发送内容、@提醒等未要求的能力。
- 不引入任何第三方包；不部署到线上。
- 不提交口令、密码、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/` 与任何 `checks.json`；389、384 的检查脚本本任务不需要改动（新端点不与它们断言的路径冲突）。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/385
```

两项检查：`deliver`（草稿不唤醒、发送一次发全部、保存即发送、等待命令立刻结束并列出剪辑名/镜头/人/内容、已送达不重复唤醒、标状态不唤醒、积压意见只送达一次、错误口令拒绝）、`status`（三种状态改后读回即新值、需要你回答带问题、任何登录者读到全部已发送意见及写的人、草稿不能标、人不能标、跨剪辑隔离）。两项验收标准都被覆盖，无 uncovered。检查只需本机 Python，不需要样片与 node。

回归：`python <stride-toolbox>/scripts/run_checks.py .stride/389` 与 `python <stride-toolbox>/scripts/run_checks.py .stride/384` 仍须全过（`roles` 需本机样片 `edits/ai-talk-sample` 和 node）。

## 收尾

按 `stride-workbench` 执行者流程：勾选 `passed_criteria`，用中文写结论（每条标准验证了什么、看到了什么），登记产出（`server/` 与 `tools/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。