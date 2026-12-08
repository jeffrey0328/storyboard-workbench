# 交接单：任务 402（实现开放注册与默认不可见（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

任何人都能注册新账号（名字加密码），注册后直接登录，不需要邀请链接。新账号默认看不到任何剪辑：列表为空，直接读取剪辑、媒体或意见都被拒（403，固定中文「没有权限查看这条剪辑」）。主人、现有受邀账号和 Agent 口令的可见范围不变。只做后台接口，页面接入由「页面接入开放注册」负责。

## 依据

- `docs/usage-and-ui.md` § Decided for accounts, settings and the installable app：D9（开放注册、新账号默认不可见、现有受邀不变）、T8（访问模型与字段）、T9（注册端点与校验）。
- 现有 `server/app.py` 的写法沿用：
  - `invite_redeem`（约 420 行）：名字查重、密码至少 8 位、scrypt、建会话、Set-Cookie 的完整模式与错误文案（「请填显示名和密码」「密码至少 8 位」「这个名字已经有人用了」）。
  - `is_public`（约 275 行）：login/logout 与邀请查询/兑换的放行写法。
  - `Store.__init__`（约 127 行）：建表都在启动时 `CREATE TABLE IF NOT EXISTS`。
  - `list_edits` / `get_edit` / `get_media` / `check_edit_for_comment` / `comment_list`：剪辑读取路径，本任务在它们里面加可见性守卫。
  - `auth_login` / `auth_me`：响应体加 `access` 字段。
- 权限表 `PERMISSIONS` 不改：注册者角色仍是 `invited`，写剪辑类端点本来就被角色门挡住；本任务只加「能看到哪些剪辑」这一层。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补注册端点与访问模型两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录：改了什么／为何／涉及） |
| 不动 | `.stride/toolbox/`、`.stride/402/checks.json`、本文件、任何页面文件（`*.html`、`*.js`、`*.css`）、`edits/`、`PERMISSIONS` 表、认证门、现有接口行为 |

## 步骤

1. **库结构**（`Store.__init__`，在现有建表之后）：
   - `PRAGMA table_info(users)` 查列；缺 `access` 就 `ALTER TABLE users ADD COLUMN access TEXT NOT NULL DEFAULT 'all'`；缺 `origin` 就 `ALTER TABLE users ADD COLUMN origin TEXT NOT NULL DEFAULT 'invite'`。（SQLite 的 ALTER 无 IF NOT EXISTS，必须先查列，保证旧数据文件夹升级幂等。）
   - `CREATE TABLE IF NOT EXISTS edit_grants (user_id INTEGER NOT NULL, edit_id TEXT NOT NULL, PRIMARY KEY (user_id, edit_id))`。本任务只建表，不写授权接口（「实现按剪辑授权（后台）」负责）。
2. **注册端点**：
   - `is_public` 加一条：`method == "POST" and segs == ["api", "auth", "register"]` 放行。
   - `do_POST` 加分支 `segs == ["api", "auth", "register"]` → 新方法 `auth_register()`。
   - `auth_register()` 照 `invite_redeem` 的校验顺序：名字 strip 后为空 → 400「请填显示名和密码」；密码非字符串或长度 < 8 → 400「密码至少 8 位」；名字已存在（含主人）→ 400「这个名字已经有人用了」；`INSERT INTO users (name, role, pw_hash, created, access, origin) VALUES (?, 'invited', ?, ?, 'listed', 'register')`；`create_session` 建 30 天会话；返回 200 `{"user": {"name": …, "role": "invited", "access": "listed"}}` 加 Set-Cookie。`sqlite3.IntegrityError` 兜底回 400「这个名字已经有人用了」（照 redeem）。
3. **可见性守卫**（新方法，放在 `get_edit` 附近）：
   - `can_see_edit(self, edit_id)`：`self.identity` 角色是 owner/agent → True；否则按 `user_id` 查 `users.access`，`all` → True；`listed` → 查 `edit_grants` 有无 (user_id, edit_id) 行。
   - `guard_edit(self, edit_id)`：不可见就 `self.reject(403, "没有权限查看这条剪辑")` 返回 False，否则 True。
   - 插入点（都在现有编号/存在性校验之前或紧随其后，拒绝时不读内容、不写库）：
     - `get_edit` 开头。注意 `create_edit`/`submit`/`review` 内部复用 `get_edit`，调用者是 owner/agent，守卫恒过，行为不变。
     - `get_media`：解析出 edit_id 后、取文件之前。
     - `comment_list` 开头；`check_edit_for_comment` 里（覆盖写意见与发送）。
   - `list_edits`：身份是 listed 时 SQL 加 `AND id IN (SELECT edit_id FROM edit_grants WHERE user_id = ?)`；其余身份不变。
4. **响应加 access**：
   - `auth_login`：SELECT 加 `access` 列，响应 user 里带 `access`。
   - `invite_redeem`：响应 user 里带 `"access": "all"`。
   - `auth_me`：owner/agent 返回 `"access": "all"`；invited 按 user_id 查库返回实际值。
5. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改 `PERMISSIONS` 表、认证门、现有接口的行为与错误文案；登录、邀请、Agent 口令流程不变。
- 不做授权管理接口、用户管理、改名改密（后续任务）；不做任何页面改动；不引入第三方包；不部署到线上。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/402
```

两项检查（`check_register.py`，临时数据文件夹，不需要样片和 node）：

- `register`（标准「实现开放注册」）：无邀请直接注册成功并带 30 天会话 cookie；库里是 listed/register；me 报 listed；新凭据可登录、错密码 401；重名（含主人名）、短密码、空名字、空密码、坏请求体都被拒且文案固定；主人 me 报 all；邀请兑换仍成功且受邀行是 all/invite；Agent me 报 all。
- `deny`（标准「实现新账号默认不可见」）：主人建两条剪辑后，注册账号列表为空；单条读取、视频、截图、意见读、写意见、发送意见全部 403「没有权限查看这条剪辑」；主人与受邀账号列表和单条读取不变；Agent 口令读取不变；匿名仍 401；拒绝没有留下任何意见行。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
python <stride-toolbox>/scripts/run_checks.py .stride/386
python <stride-toolbox>/scripts/run_checks.py .stride/387
python <stride-toolbox>/scripts/run_checks.py .stride/390
python <stride-toolbox>/scripts/run_checks.py .stride/389
```

其中 384 的 `roles` 与 389 需要本机样片 `edits/ai-talk-sample` 和 node。响应体加 `access` 是增量字段，现有检查只断言已有字段，不受影响。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准，用中文写结论（每条标准验证了什么、看到了什么：注册怎么走、对谁拒绝、谁的可见范围没变；不写命令名与通过数），登记产出（`server/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。提交与合并请求按项目 Git 流程：任务分支提交，合并请求目标为主干。