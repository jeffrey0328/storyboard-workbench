# 交接单：任务 402 返工（实现注册即主人与按主人隔离的剪辑（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。
- 回归运行若刷新了其他任务文件夹里的 `check-result.json`，收尾前用 `git checkout --` 还原，不提交它们。

## 目标

模型纠正（用户 2026-12-08）：注册者就是主人。任何人注册后立即成为主人账号，拥有自己的剪辑空间，能新建自己的剪辑。每个主人只看到自己的剪辑和被邀请进的剪辑；别人的剪辑列表不出现、直接读取被拒（403「没有权限查看这条剪辑」），对别人剪辑的写操作被拒（403「没有权限操作这条剪辑」）。现有剪辑归原主人；现有受邀账号仍看到原主人的全部剪辑；Agent 口令代表原主人行事。只做后台接口，邀请勾选由「实现邀请勾选（后台）」负责。

## 依据

- `docs/usage-and-ui.md` § Decided for the owner model：D15（注册即主人）、D16（邀请勾选，本任务不做）、T17（归属与可见性）、T18（邀请，本任务不做）、T20（检查脚本由高级档更新，已完成）。
- 上一轮已实现（本任务在其上改）：`POST /api/auth/register` 公开端点与校验、`users.access/origin` 列、`edit_grants` 表、`can_see_edit/guard_edit` 守卫、`list_edits` 过滤、登录/兑换/me 的 access 字段。本轮把「受限账号」语义换成「主人＋归属」语义。
- 现有写法沿用：`Store.__init__` 启动建表/查列迁移（PRAGMA table_info 守卫，幂等）；`check_edit_id` 先校验编号；`reject` 固定中文错误；`invite_redeem` 的建号模式。
- 原主人 = `SELECT id FROM users WHERE role='owner' ORDER BY id LIMIT 1`（部署时命令创建的那个账号）。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（更新注册与归属两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/402/checks.json`、本文件、任何页面文件、`edits/`、`PERMISSIONS` 表的角色集合、认证门、改名改密接口行为 |

## 步骤

1. **库迁移**（`Store.__init__`，PRAGMA 查列守卫，幂等）：
   - `edits` 补 `owner_id INTEGER`；`UPDATE edits SET owner_id = (原主人) WHERE owner_id IS NULL`。
   - `users` 补 `inviter_id INTEGER`；`UPDATE users SET inviter_id = (原主人) WHERE role='invited' AND inviter_id IS NULL`。
   - `agent_tokens` 补 `owner_id INTEGER`；`UPDATE agent_tokens SET owner_id = (原主人) WHERE owner_id IS NULL`。
   - `access` 列保留但不再读写；`edit_grants` 保留（邀请勾选任务用）。
2. **身份**（`resolve_identity`）：Agent 查 `SELECT name, owner_id FROM agent_tokens`，identity 带 `owner_id`；会话身份不变（user_id/role/name）。
3. **可见性**（替换上一轮基于 access 的实现）：
   - 归属 uid：owner → 本人 user_id；agent → identity.owner_id；invited → 查本人 `inviter_id`。
   - `can_see_edit(edit_id)`：owner/agent → `edits.owner_id == 归属uid` 或 `edit_grants(归属uid, edit_id)` 存在；invited → `edits.owner_id == inviter_id` 或 `edit_grants(本人user_id, edit_id)` 存在。
   - `guard_edit`（读守卫）文案不变：403「没有权限查看这条剪辑」。插入点不变：`get_edit`、`get_media`、`comment_list`、`check_edit_for_comment`。
   - `list_edits`：按同一规则过滤（owner/agent：`owner_id = 归属uid OR id IN (SELECT edit_id FROM edit_grants WHERE user_id = 归属uid)`；invited：`owner_id = inviter_id OR id IN (…本人user_id…)`）。
4. **写归属守卫**（新方法 `guard_own_edit(edit_id)`）：仅 owner/agent 可写（角色门已保证）；`edits.owner_id != 归属uid` → 403「没有权限操作这条剪辑」。插入点：`patch_edit_handler`、`restore_edit_handler`、`submit_edit_handler`、`review_edit_handler`、`put_shot`、`put_data`、`put_media`，都在 `check_edit_id` 之后、内容/状态校验之前。
5. **新建归属**（`create_edit`）：INSERT 带 `owner_id`（owner → user_id；agent → identity.owner_id）。
6. **注册改主人**（`auth_register`）：`INSERT INTO users (name, role, pw_hash, created, origin) VALUES (?, 'owner', ?, ?, 'register')`；响应 `{"user": {"name": …, "role": "owner"}}`，不再带 access。校验顺序与文案不变。
7. **邀请兑换**（`invite_redeem`）：INSERT 带 `inviter_id = 邀请的 created_by`；响应不再带 access。
8. **去掉 access 响应字段**：`auth_login`、`auth_me` 的 user 里不再返回 access（me：owner/agent/invited 都只返回 name/role）。
9. **意见等待**（`comments_wait`）：只返回 Agent 归属主人可见剪辑下的意见（`edit_id IN (该主人的可见集合)`，用与 list_edits 相同的子查询）。
10. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改 `PERMISSIONS` 表、认证门、改名改密接口；登录、邀请、Agent 口令的认证方式不变。
- 不做邀请勾选、受邀者管理接口（任务 404/405）；不做任何页面改动；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/402
```

两项检查（`check_register.py`，临时数据文件夹，不需要样片和 node）：

- `register`（标准「实现注册即主人」＋反馈标准）：注册即主人（role owner、origin register、30 天会话）；me 报 owner；新主人立即能新建剪辑且出现在自己列表；新凭据可登录、错密码 401；重名（含主人名）、短密码、空名字、空密码、坏请求体被拒且文案固定；受邀兑换仍成功、inviter_id 指向邀请人、仍看到原主人的剪辑；Agent me 正常。
- `isolation`（标准「实现按主人隔离」＋反馈标准）：另一位主人看不到原主人的剪辑（列表空、单条/媒体/截图/意见读写发送全 403 查看文案）；各自新建后两边列表互不泄漏；原主人对别人的剪辑 PATCH/PUT data/restore/submit/review 全 403 操作文案；自己改自己的剪辑成功；受邀者只看到邀请人的剪辑、读别人的被拒、写被角色门拒；Agent 只看到归属主人的剪辑、写别人的被拒、代理新建归入归属主人空间；匿名 401；拒绝不留意见行；现有剪辑 owner_id 归原主人。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
python <stride-toolbox>/scripts/run_checks.py .stride/386
python <stride-toolbox>/scripts/run_checks.py .stride/387
python <stride-toolbox>/scripts/run_checks.py .stride/390
python <stride-toolbox>/scripts/run_checks.py .stride/389
python <stride-toolbox>/scripts/run_checks.py .stride/403
```

其中 384 的 `roles` 与 389 需要本机样片 `edits/ai-talk-sample` 和 node。这些检查都是单主人＋受邀＋Agent 的场景，受邀者仍看到邀请人（原主人）的剪辑，语义不变，应原样通过；若有不过，停下报告，不要改检查。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准（1453、1454、1474），用中文写结论（每条标准验证了什么、看到了什么：注册成什么、谁能看到什么、对谁拒绝；不写命令名与通过数），登记产出（`tools.stride.add_output_directory`，directory 为项目根目录，clear_first），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。Git：任务分支提交（标题带「任务 402」），push，开合并请求目标 main，不自己合并。