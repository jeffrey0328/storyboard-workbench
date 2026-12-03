# 交接单：任务 384（实现登录、邀请与角色（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。`check_server.py` 已由高级档改成带口令请求，执行者不动它。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

给后台加账号层：主人账号在服务器上用命令创建；主人能生成邀请链接（只能用一次，7 天后失效），受邀的人用它设显示名和密码并自动登录；登录后 30 天内不用再登；没登录时后台什么都不给。主人、受邀者、Agent 三种身份按权限表放行；Agent 用自己的口令上传剪辑。只做后台与命令，登录页和动效由任务 392 负责。

## 依据

- `docs/usage-and-ui.md`：T5（主人账号由服务器命令创建；邀请一次性、7 天失效；受邀者自设显示名和密码；密码用 scrypt 哈希；登录是 HttpOnly cookie、30 天；角色为主人和受邀者）、T3（Agent 用命令行脚本交互，口令存本机 git-ignored 文件）、D1（数据文件夹整体拷走即可搬迁）。
- 任务 389 产出：`server/app.py`（Store、Handler、现有接口与数据布局 `sbw.db` + `edits/<id>/edit.json` + `edits/<id>/media/`）、`tools/sbw.py`（push 命令）。本任务在其上改，不重写。
- 原型 `.stride/383/prototype/app.js`、`mauth.js`（已核源码）：登录用账号＋密码；设密码页要求显示名、密码至少 8 位、两次输入一致（两次一致由页面查，后台只收一个密码字段）；邀请链接路径为 `/invite/<token>`。
- 后续任务端点路径由本单权限表约定，386/387/390 实现时沿用：新建 `POST /api/edits`（主人和 Agent 都能新建，见 386 标准）、改名/置顶/归档 `PATCH /api/edits/<id>`（仅主人）、找回 `POST /api/edits/<id>/restore`（主人和 Agent，386 的找回由命令完成）、改镜头 `PUT /api/edits/<id>/shots/<镜头>`（仅主人，387）、审阅通过/要求修改 `POST /api/edits/<id>/review`（仅主人，390）、再次提交 `POST /api/edits/<id>/submit`（主人和 Agent，390）。意见端点（385）路径未定，不入表，由 385 的交接单登记。
- 镜头状态标记（待改/已改/通过）已暂缓（D3），不入权限表；任务描述里「改镜头状态」指该暂缓项，权限矩阵以验收标准为准。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `tools/sbw.py` |
| 修改 | `server/README.md` |
| 修改 | `.gitignore`（加一行 `tools/sbw-token.txt`） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/384/checks.json`、本文件、`index.html`、`edit.html`、`home.js`、`edits/` 下任何文件 |

## 步骤

1. **命令行子命令**（`server/app.py`）：加可选位置参数 `command`（`nargs="?"`，缺省 `serve`，choices：`serve`、`create-owner`、`create-agent-token`）和 `--name`。`serve` 走现有启动逻辑，行为不变。
   - `create-owner --name <名字>`：密码从 stdin 读一行（只去掉行尾换行，不去空格）。名字去空白后非空、密码至少 8 位，否则中文错误、退出码非 0。已存在主人账号时拒绝（中文错误「主人账号已存在」，退出码非 0）——主人只有一个。成功打印「主人账号已创建：<名字>」。
   - `create-agent-token --name <名字>`：名字必填；生成 `secrets.token_urlsafe(32)`，stdout 只打印口令这一行（供脚本捕获），库里只存哈希。可创建多个。
2. **新表**（`sbw.db`，启动时 `CREATE TABLE IF NOT EXISTS`；时间一律 INTEGER epoch 秒）：
   - `users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, role TEXT NOT NULL, pw_hash TEXT NOT NULL, created INTEGER)`，role 取 `owner`/`invited`。
   - `agent_tokens(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE, created INTEGER)`。
   - `invites(id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, created_by INTEGER, created INTEGER, expires INTEGER, used INTEGER, used_by INTEGER)`，`used`/`used_by` 未用时为 NULL。
   - `sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, user_id INTEGER, created INTEGER, expires INTEGER)`。
   - 密码哈希：`hashlib.scrypt`，n=16384、r=8、p=1、dklen=32、salt 16 字节随机；存成字符串 `scrypt$16384$8$1$<salt_hex>$<dk_hex>`；比对用 `hmac.compare_digest`。
   - Agent 口令、邀请令牌、会话令牌：`secrets.token_urlsafe(32)`，库里只存 `hashlib.sha256(令牌.encode()).hexdigest()`，按哈希查。
3. **认证与权限门**：加 `do_POST`、`do_PATCH`；`do_GET`/`do_POST`/`do_PUT`/`do_PATCH` 都先过门再进路由。门拒绝时若请求带体（`Content-Length`>0），先 `drain_body()` 再回错误。
   - 公开路由（不查身份）：`POST /api/auth/login`、`POST /api/auth/logout`、`GET /api/invites/<token>`、`POST /api/invites/<token>/redeem`。
   - 其余路由：带 `Authorization: Bearer <口令>` 就按 Agent 口令查（查不到→401 `{"error":"Agent 口令不对"}`）；否则解析 Cookie 里的 `sbw_session` 查会话（不存在或已过期→401 `{"error":"请先登录"}`）。两者都没有→401 `{"error":"请先登录"}`。
   - 权限表（方法＋路径模式→允许角色；`*` 匹配一段，末尾 `...` 匹配剩余段；按序首个命中）：

     | 方法 | 路径模式 | 允许角色 |
     |------|----------|----------|
     | GET | `/api/auth/me` | owner, invited, agent |
     | GET | `/api/edits` | owner, invited, agent |
     | GET | `/api/edits/*` | owner, invited, agent |
     | GET | `/media/*/...` | owner, invited, agent |
     | PUT | `/api/edits/*/data` | owner, agent |
     | PUT | `/api/edits/*/media/...` | owner, agent |
     | POST | `/api/invites` | owner |
     | POST | `/api/edits` | owner, agent |
     | PATCH | `/api/edits/*` | owner |
     | POST | `/api/edits/*/restore` | owner, agent |
     | PUT | `/api/edits/*/shots/*` | owner |
     | POST | `/api/edits/*/review` | owner |
     | POST | `/api/edits/*/submit` | owner, agent |
     | 未命中 | 其他 | owner, agent |

   - 角色不符→403 `{"error":"没有权限"}`。过门后没有对应 handler 的路径（表中为后续任务登记的路径）走现有 404 `{"error":"找不到"}`——本任务不实现它们的 handler。
   - 现有路由的编辑编号校验、路径安全检查保持在门之后，行为不变。
4. **账号接口**（JSON 响应 `ensure_ascii=False`，错误文案固定如下）：
   - `POST /api/auth/login`，体 `{"name","password"}`：缺字段或空→400 `{"error":"请输入名字和密码"}`；名字不存在或密码错→401 `{"error":"名字或密码不对"}`（不区分这两种情况）；成功→建会话（expires=now+2592000，固定 30 天不续期），`Set-Cookie: sbw_session=<令牌>; HttpOnly; Path=/; Max-Age=2592000; SameSite=Lax`，200 `{"user":{"name","role"}}`。名字按去空白后精确匹配（区分大小写）。
   - `POST /api/auth/logout`：删会话（若有），`Set-Cookie: sbw_session=; HttpOnly; Path=/; Max-Age=0; SameSite=Lax`，200 `{"ok":true}`。
   - `GET /api/auth/me`：200 `{"user":{"name","role"}}`；Agent 口令访问时 role 为 `agent`、name 为口令的名字。
   - `POST /api/invites`（仅主人）：200 `{"token","expires_at"}`，expires_at=now+604800（epoch 整数）。链接约定 `<origin>/invite/<token>`，页面由 392 拼，本任务不托管页面。
   - `GET /api/invites/<token>`（公开）：有效→200 `{"valid":true}`；已用→410 `{"error":"邀请链接已被使用"}`；过期→410 `{"error":"邀请链接已过期"}`；不存在→404 `{"error":"邀请链接不存在"}`。
   - `POST /api/invites/<token>/redeem`，体 `{"name","password"}`：名字去空白非空、密码至少 8 位，否则 400（`{"error":"请填显示名和密码"}`／`{"error":"密码至少 8 位"}`）；名字已被占用→400 `{"error":"这个名字已经有人用了"}`；链接校验同上（404/410）。成功→原子标记已用（`UPDATE invites SET used=?, used_by=? WHERE token_hash=? AND used IS NULL AND expires>?`，按 rowcount 判失败原因），建 invited 用户与会话，Set-Cookie 同登录，200 `{"user":{"name","role":"invited"}}`。
5. **`tools/sbw.py`**：所有请求（`put_json` 与 `stream_put_file`）带 `Authorization: Bearer <口令>`。口令来源优先级：环境变量 `SBW_TOKEN` ＞ `SBW_TOKEN_FILE` 指定的文件 ＞ `tools/sbw-token.txt`（相对脚本所在目录）。都没有→中文错误退出码非 0。其余行为不变。
6. **`.gitignore`**：加一行 `tools/sbw-token.txt`。
7. **`server/README.md`**：补英文说明（两个创建命令、口令文件约定、登录/邀请/权限一览），保持简短。
8. **`DEVLOG.md`**：最前面加一条中文记录（改了什么／为何／涉及）。

## 限制

- 不实现新建、改名、置顶、归档、找回、改镜头、意见、审阅的 handler（任务 385–390）；权限表先登记路径，过门后 404。
- 不做登录页、设密码页、头像菜单（任务 392）；不托管页面。
- 不引入任何第三方包；不改现有页面与 `edits/`；不部署到线上。
- 不提交口令、密码、数据文件夹、视频或截图到 Git；`tools/sbw-token.txt` 必须被忽略。
- 不改 `.stride/toolbox/` 与 `checks.json`。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/384
```

三项检查：`invite`（邀请与登录全流程、30 天会话、中文错误）、`guard`（未登录一律 401、密码与令牌密文存储）、`roles`（主人/受邀者/Agent 权限矩阵，含为后续任务登记的路径；Agent 口令上传与错误口令拒绝）。`roles` 需本机样片 `edits/ai-talk-sample` 和 node。两项验收标准都被覆盖，无 uncovered。

回归：`python <stride-toolbox>/scripts/run_checks.py .stride/389` 仍须全过（`check_server.py` 已改为带口令请求，判定逻辑未动）。

## 收尾

按 `stride-workbench` 执行者流程：勾选 `passed_criteria`，用中文写结论（每条标准验证了什么、看到了什么；权限矩阵写「权限层对谁放行、对谁拒绝」，后续功能本身尚未实现，不要写成已实现），登记产出（`server/` 与 `tools/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。