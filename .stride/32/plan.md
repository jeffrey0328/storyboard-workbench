# 交接单：任务 420（卡片 32，实现 Agent 成员与隔离回调（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。
- 回归运行若刷新了其他任务文件夹里的 `check-result.json`，收尾前用 `git checkout --` 还原，不提交它们。

## 目标

主人能直接添加 Agent 成员（名字＋回调地址＋勾选剪辑），凭据自动生成。Agent 用独立 Bearer 口令访问，只能看被勾选的剪辑，能写意见、标处理状态，不能通过/要求修改、不能新建/提交。被勾选剪辑上有新发送的意见（含回复）时，工作台回调该 Agent 的地址；每个 Agent 地址与密钥独立，载荷带签名、只含它可见的内容；送不到自动重试直到送达，一个 Agent 失败不影响其他，不重复推送。踢出 Agent 后口令立即失效。只做后台接口。

## 依据

- `docs/usage-and-ui.md` § Decided for members, levels and Agent callbacks：D20、T23（Agent 成员表与能力）、T24（回调投递、签名、按成员隔离、重试、游标去重）。
- 现状（先读代码再动手）：`resolve_identity`（约 335）Bearer 分支查 `agent_tokens`；`can_see_edit`（约 953）/`list_edits`（约 684）/`attribution_uid`（约 924）按归属与 `edit_grants`；`can_write_comment`（任务 419 加）控制意见写权限；`check_edit_for_comment`（约 1371）；`comment_post`（约 1385，`payload.get("send")` 分支落 sent）与 `comment_send_all`（约 1436）是发送入口；`comment_patch`（约 1482）标状态；`main()`（约 1804）用 `ThreadingHTTPServer`。`hmac`、`urllib.request`、`json`、`secrets` 已导入；`threading` 若未导入则补。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补 Agent 成员与回调两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/32/checks.json`、本文件、任何页面文件、`edits/`、认证门、现有角色（owner/invited/agent）的接口行为、成员两级权限 |

## 步骤

1. **库**（`Store.__init__`，CREATE IF NOT EXISTS）：
   - `agent_members (id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, name TEXT, token_hash TEXT NOT NULL UNIQUE, callback_url TEXT, secret TEXT, created INTEGER)`
   - `agent_member_grants (member_id INTEGER NOT NULL, edit_id TEXT NOT NULL, PRIMARY KEY (member_id, edit_id))`
   - `callback_queue (id INTEGER PRIMARY KEY AUTOINCREMENT, member_id INTEGER, comment_id INTEGER, payload TEXT, created INTEGER, delivered INTEGER, attempts INTEGER NOT NULL DEFAULT 0, next_attempt INTEGER, UNIQUE (member_id, comment_id))`
2. **身份**（`resolve_identity` Bearer 分支）：先查 `agent_tokens`（命中→role agent，不变）；未命中再查 `agent_members WHERE token_hash=?`，命中→`{"role":"agent_member","name":…,"member_id":id,"owner_id":owner_id}`；都未命中→401「Agent 口令不对」。
3. **可见性**：
   - `can_see_edit`：role agent_member → 查 `agent_member_grants(member_id, edit_id)` 存在即可见（在现有分支前加）。
   - `list_edits`：role agent_member → `AND id IN (SELECT edit_id FROM agent_member_grants WHERE member_id=?)`。
   - `can_write_comment`：role agent_member → True（可见性已由 guard_edit 保证）。
4. **权限表**（`PERMISSIONS` 给现有行追加 agent_member 角色，不新增写剪辑类权限）：
   - GET `api/edits`、`api/edits/*`、`media/*/...`、`api/edits/*/comments`：加 agent_member。
   - POST `api/edits/*/comments`、`api/edits/*/comments/send`：加 agent_member。
   - PATCH `api/edits/*/comments/*`：加 agent_member。
   - 新增管理行（仅 owner）：`("POST",["api","agents"],("owner",))`、`("GET",["api","agents"],("owner",))`、`("PATCH",["api","agents","*"],("owner",))`、`("DELETE",["api","agents","*"],("owner",))`。
   - review/submit/create/patch edit/restore/shots/data/media PUT/invites/invitees 不加 agent_member（角色门自动 403）。
5. **管理接口**（都先过 owner 角色门）：
   - `POST /api/agents` `agent_create()`：体 name strip 非空（400「请填 Agent 名字」）；callback_url 必须以 http:// 或 https:// 开头且能 urlsplit 出 netloc（400「回调地址不合法」）；edits 非空 list（400「请勾选剪辑」），每条 check_edit_id 且 owner_id==本人（400「只能勾选自己的剪辑」）。token=secrets.token_urlsafe(32)、secret=secrets.token_hex(16)；INSERT agent_members（owner_id=本人）+ grants。返回 200 `{"id","name","token","secret","callback_url","edits"}`（token/secret 仅此一次返回）。
   - `GET /api/agents` `agent_list()`：本人 owner_id 的成员，`{"agents":[{"id","name","callback_url","secret","created","edits":[{"id","title"}]}]}`。
   - `PATCH /api/agents/<id>` `agent_update()`：成员存在且 owner_id==本人（否则 404「找不到这个 Agent」）；体 edits 校验同创建；DELETE 旧 grants + INSERT 新集合；返回 `{"ok":True,"edits":…}`。
   - `DELETE /api/agents/<id>` `agent_delete()`：成员存在且 owner_id==本人（否则 404）；DELETE grants、callback_queue（该 member）、agent_members；返回 `{"ok":True}`。
   - 路由：do_GET/do_POST/do_PATCH/do_DELETE 按现有分支写法添加。
6. **回调入队**（新方法 `enqueue_callbacks(con, edit_id, comment_rows)`）：对每条 sent 意见，查该剪辑授予的 agent_member（JOIN agent_member_grants），逐成员 `INSERT OR IGNORE INTO callback_queue (member_id, comment_id, payload, created, next_attempt) VALUES (?,?,?,?,?)`（next_attempt=now）；payload=JSON `{"edit_id","title","shot","author","text","comment_id","sent_at"}`（title 查 edits）。在 `comment_post` 的 send 分支 commit 后、`comment_send_all` commit 后调用（用同一 con 或新 con 均可，须在意见落库后）。
7. **投递线程**（模块级 `callback_dispatcher(store)`）：daemon 线程，循环 sleep 0.3s；取 `callback_queue WHERE delivered IS NULL AND next_attempt<=now ORDER BY id LIMIT 50`；逐条：body=payload 编码，sig=hmac.new(secret, body, sha256).hexdigest()（secret 查 agent_members），urllib.request POST callback_url，headers `Content-Type: application/json`、`X-SBW-Signature: sig`、`X-SBW-Member-Id: member_id`，timeout 5；2xx → `UPDATE delivered=now`；异常或非 2xx → `attempts+1, next_attempt=now+min(60, 2**attempts)`；每条独立 commit，一个失败不影响其他。成员已删（查不到 secret）→ 标记 delivered 丢弃。`main()` serve 分支启动该线程。
8. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改认证门、现有 owner/invited/agent 行为、成员两级权限、邀请勾选；部署主人的 agent_tokens 不变。
- 不做任何页面改动；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/32
```

两项检查（`check_agents.py`，临时数据文件夹，不需要样片和 node；callback 模式自起两个本地接收服务）：

- `member`（标准「实现 Agent 成员」）：添加返回独立 token/secret；Agent 只见勾选剪辑、读未勾选 403、能写意见与标处理、审阅/新建/提交 403；我的 Agent 列表可见、别家主人看不到也不能删（404）；空名字/坏地址/空勾选/勾别人被拒；部署 Agent 与匿名管理被拒；删除后口令 401。
- `callback`（标准「实现隔离回调」）：勾选剪辑上的 sent 意见恰好回调授予的 Agent 一次，载荷 edit_id/text/shot 正确、HMAC 签名可验证；未勾选剪辑的意见不回调；一个 Agent 地址失败时另一个照常收到，失败方恢复后自动重试送达、签名正确，成功方不重复。

**回归**（仍须全过，路径用看板编号）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/3
python <stride-toolbox>/scripts/run_checks.py .stride/4
python <stride-toolbox>/scripts/run_checks.py .stride/5
python <stride-toolbox>/scripts/run_checks.py .stride/6
python <stride-toolbox>/scripts/run_checks.py .stride/9
python <stride-toolbox>/scripts/run_checks.py .stride/8
python <stride-toolbox>/scripts/run_checks.py .stride/20
python <stride-toolbox>/scripts/run_checks.py .stride/21
python <stride-toolbox>/scripts/run_checks.py .stride/22
python <stride-toolbox>/scripts/run_checks.py .stride/23
python <stride-toolbox>/scripts/run_checks.py .stride/31
```

其中 3 的 roles 与 8 需要本机样片 `edits/ai-talk-sample` 和 node。现有检查不涉及 Agent 成员，应原样通过；若有不过，停下报告，不要改检查。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准（1493、1494），用中文写结论（每条标准验证了什么、看到了什么；不写命令名与通过数），登记产出（`tools.stride.add_output_directory`，directory 为项目根目录，clear_first），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。Git：任务分支提交（标题带「任务 420」），push，开合并请求目标 main，不自己合并。