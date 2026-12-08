# 交接单：任务 403（实现账号自助改名改密（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

任何登录的人（主人、受邀、注册）都能改自己的显示名字和密码。改名字查重；改密码验旧密码、新密码至少 8 位；改密后其他设备的会话失效，当前会话保持。改名后本人历史意见的作者名跟着变；授权记录按账号编号保存，不受改名影响。只做后台接口，设置页由「页面接入设置页与账号自助」负责。

## 依据

- `docs/usage-and-ui.md` § Decided for accounts, settings and the installable app：D11（设置页含自助改名改密）、T11（改名查重并更新意见作者名；改密验旧、吊销其他会话、保留当前；授权按账号编号）。
- 现有 `server/app.py` 写法沿用：`auth_login` 的 `verify_password`、`hash_password`、`create_session`；`invite_redeem` 的名字查重与错误文案（「这个名字已经有人用了」「密码至少 8 位」）；`PERMISSIONS` 表的角色门写法。
- 意见表 `comments` 冗余存 `author` 文本，改名时按 `user_id` 一并更新。
- 「实现开放注册与默认不可见（后台）」先合并，`users.access`/`users.origin`/`edit_grants` 已存在；本任务不动它们。检查脚本对 `edit_grants` 的存在做了兼容（表在就验证授权行不受改名影响）。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补两个新接口两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/403/checks.json`、本文件、任何页面文件、`edits/`、认证门、现有接口行为 |

## 步骤

1. **权限表**（`PERMISSIONS`，加在 `GET api/auth/me` 一行附近）：
   - `("PATCH", ["api", "auth", "me"], ("owner", "invited"))`
   - `("POST", ["api", "auth", "password"], ("owner", "invited"))`
   Agent 不在允许角色里（门自动 403），匿名 401。其余行不动。
2. **路由**：`do_PATCH` 加 `segs == ["api", "auth", "me"]` → `auth_rename()`；`do_POST` 加 `segs == ["api", "auth", "password"]` → `auth_password()`。
3. **改名** `auth_rename()`（校验顺序固定，拒绝不改库）：
   1. 体用 `read_json_body()`；`name` strip 后为空 → 400「请填显示名」。
   2. 查 `users` 是否已有同名且不是自己 → 400「这个名字已经有人用了」。
   3. `UPDATE users SET name = ? WHERE id = ?`（自己的 `user_id`）；`UPDATE comments SET author = ? WHERE user_id = ?`。
   4. 返回 200 `{"user": {"name": 新名, "role": 角色, "access": 实际值}}`（access 查库，与 me 相同）。
   5. `sqlite3.IntegrityError` 兜底 400「这个名字已经有人用了」。改成自己的名字允许（幂等成功）。
4. **改密** `auth_password()`（校验顺序固定，拒绝不改库）：
   1. 体用 `read_json_body()`；`old_password`、`new_password` 都必须是字符串；`new_password` 长度 < 8 → 400「密码至少 8 位」。
   2. 查本人 `pw_hash`，`verify_password` 不过 → 400「旧密码不对」。
   3. `UPDATE users SET pw_hash = ? WHERE id = ?`（新 hash）。
   4. `DELETE FROM sessions WHERE user_id = ? AND token_hash != ?`（当前会话的 token_hash 保留；当前 cookie 用 `get_cookie(SESSION_COOKIE)` 取）。
   5. 返回 200 `{"ok": True}`。
5. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改认证门、现有接口行为与错误文案；登录、邀请、注册、Agent 口令流程不变。
- 不做用户管理（移除他人、作废邀请）、不做授权接口（其他任务）；不做任何页面改动；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/403
```

两项检查（`check_account.py`，临时数据文件夹，不需要样片和 node），都覆盖标准「实现自助改名改密」：

- `name`：受邀者改名成功（去空格）、me 与意见作者名同步更新；授权行（若表已存在）不变；重名（含主人名）、空名字被拒且文案固定；改自己名字允许；主人也能改；Agent 403、匿名 401。
- `password`：旧密码错 400「旧密码不对」、新密码短 400「密码至少 8 位」、缺字段 400；成功后当前会话仍有效、另一设备会话 401；旧密码登录 401、新密码登录 200；主人也能改；Agent 403、匿名 401。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
python <stride-toolbox>/scripts/run_checks.py .stride/402
```

其中 384 的 `roles` 需要本机样片 `edits/ai-talk-sample` 和 node。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准，用中文写结论（每条标准验证了什么、看到了什么；不写命令名与通过数），登记产出（`server/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。提交与合并请求按项目 Git 流程：任务分支提交，合并请求目标为主干。