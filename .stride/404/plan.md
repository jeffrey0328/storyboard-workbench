# 交接单：任务 404（实现邀请勾选（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。
- 回归运行若刷新了其他任务文件夹里的 `check-result.json`，收尾前用 `git checkout --` 还原，不提交它们。

## 目标

主人生成邀请链接时勾选对方能看自己的哪些剪辑；受邀者建账号后只看到被勾选的剪辑（含视频、截图、意见），未勾选的列表不出现、直接读取被拒。主人之后可以给受邀者追加或收回可见剪辑，改动立即生效；全部收回后受邀者看不到该主人的任何剪辑。之后新建的剪辑不会自动扩散给已勾选的受邀者。不带勾选的旧式邀请（旧链接、旧工具调用）保持原语义：受邀者看到邀请人的全部剪辑。只做后台接口，界面由「页面接入我的受邀者与邀请勾选」负责。

## 依据

- `docs/usage-and-ui.md` § Decided for the owner model：D16（邀请时勾选、可追加收回）、T17/T18（归属与邀请授予）。
- 任务 402 返工后的现状（先读代码再动手）：
  - `users.access` 列存在但闲置（默认 'all'）——本任务重新启用：受邀账号 'all'＝看邀请人全部剪辑（旧式），'listed'＝只看 `edit_grants` 里授予的剪辑。主人/Agent 不读这列。
  - `users.inviter_id`、`edits.owner_id`、`edit_grants(user_id, edit_id)` 已就位。
  - `attribution_uid()`（约 721 行）：受邀者的归属 uid＝邀请人；`can_see_edit`（约 750 行）与 `list_edits`（约 684 行）目前对受邀者一律「邀请人的全部剪辑＋本人 grants」。
  - `invite_create`（约 496 行）目前忽略请求体；`invite_redeem`（约 530 行）建 invited 账号、inviter_id＝邀请的 created_by。
  - `PERMISSIONS` 表：`POST /api/invites` 仅 owner。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补邀请勾选与授予管理两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/404/checks.json`、本文件、任何页面文件、`edits/`、认证门、注册/登录/改名改密/归属守卫的现有行为 |

## 步骤

1. **库**（`Store.__init__`）：`CREATE TABLE IF NOT EXISTS invite_edits (invite_id INTEGER NOT NULL, edit_id TEXT NOT NULL, PRIMARY KEY (invite_id, edit_id))`。不加新列。
2. **邀请带勾选**（`invite_create`）：
   - 体用 `read_json_body()`。`edits` 缺省或为 None → 旧式邀请（不写 invite_edits，语义不变）。
   - `edits` 存在：必须是 list 且非空，否则 400「请勾选对方能看的剪辑」；每项必须是字符串且 `check_edit_id` 通过（不合法 400「剪辑编号不合法」、不存在 404「找不到这条剪辑」）；每条 `owner_id` 必须等于本人 user_id，否则 400「只能勾选自己的剪辑」。
   - INSERT invites 后取 `cur.lastrowid`，逐条 INSERT invite_edits。响应加 `"edits": 勾选列表或 null`。
3. **兑换落授予**（`invite_redeem`）：建号后查该邀请的 invite_edits；有勾选 → 逐条 INSERT `edit_grants(新uid, edit_id)` 并 `UPDATE users SET access='listed' WHERE id=新uid`；无勾选 → 不动（access 保持 'all'）。其余流程与文案不变。
4. **受邀可见性改为按 access**：
   - `can_see_edit`：invited 且 access='listed' → 只查 `edit_grants(本人uid, edit_id)`（不再看邀请人归属）；invited 且 access='all' → 现行规则不变；owner/agent 不变。
   - `list_edits`：invited 且 listed → `AND id IN (SELECT edit_id FROM edit_grants WHERE user_id = 本人uid)`；其余分支不变。
   - access 在身份解析后查一次即可（`resolve_identity` 的会话 SELECT 加 `users.access`，identity 带上；agent/owner 忽略）。
5. **追加/收回**（新端点 `PATCH /api/invitees/<user_id>`）：
   - `PERMISSIONS` 加 `("PATCH", ["api", "invitees", "*"], ("owner",))`；`do_PATCH` 加分支。
   - 目标用户必须存在且 `inviter_id == 本人uid`，否则 404「找不到这个受邀者」（别的主人管理我的受邀者也是 404）。
   - 体 `edits` 必须是 list（可为空＝全部收回）；每项校验同步骤 2（编号、存在、`owner_id == 本人`，文案相同）。
   - `DELETE FROM edit_grants WHERE user_id=目标`，逐条 INSERT 新集合；`UPDATE users SET access='listed' WHERE id=目标`（旧式受邀者就此转为按勾选）。
   - 返回 200 `{"ok": True, "edits": 新集合}`。
6. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改认证门、注册/登录/改名改密、归属守卫、意见接口的现有行为；旧式邀请（不带勾选）语义不变。
- 不做受邀者列表/移除/邀请作废（任务 405）；不做任何页面改动；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/404
```

两项检查（`check_grants.py`，临时数据文件夹，不需要样片和 node）：

- `select`（标准「实现邀请勾选」）：勾选 [A] 的邀请兑换后列表恰为 {A}，读 B 的剪辑/媒体/意见全 403，A 的意见可写可读；主人后来新建 C 不扩散；旧式邀请兑换后仍看到邀请人全部剪辑；空勾选、未知编号、非 list、勾别人的剪辑被拒且文案固定；受邀者与 Agent 建邀请 403。
- `manage`（标准「实现追加与收回」）：追加 [A,B] 立即生效；收回为空后列表空、单读 403；再给回 [B] 生效；勾别人的剪辑/未知编号 400；未知受邀者 404；别的主人管理我的受邀者 404；受邀者/Agent 管理 403；旧式受邀者被管理后转为只看勾选。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
python <stride-toolbox>/scripts/run_checks.py .stride/386
python <stride-toolbox>/scripts/run_checks.py .stride/387
python <stride-toolbox>/scripts/run_checks.py .stride/390
python <stride-toolbox>/scripts/run_checks.py .stride/389
python <stride-toolbox>/scripts/run_checks.py .stride/402
python <stride-toolbox>/scripts/run_checks.py .stride/403
```

其中 384 的 `roles` 与 389 需要本机样片 `edits/ai-talk-sample` 和 node。现有检查都用不带勾选的旧式邀请，语义保持不变，应原样通过；若有不过，停下报告，不要改检查。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准（1456、1457），用中文写结论（每条标准验证了什么、看到了什么；不写命令名与通过数），登记产出（`tools.stride.add_output_directory`，directory 为项目根目录，clear_first），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。Git：任务分支提交（标题带「任务 404」），push，开合并请求目标 main，不自己合并。