# 交接单：任务 405（实现管理我的受邀者（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。
- 回归运行若刷新了其他任务文件夹里的 `check-result.json`，收尾前用 `git checkout --` 还原，不提交它们。

## 目标

主人能看到自己邀请的所有人（名字、创建时间、可见范围、各自可见的剪辑），能移除受邀者（立即掉线、不能再登录，其历史意见保留），能作废自己尚未使用的邀请链接（作废后打开提示已失效、不能再建账号；已使用的邀请不受影响）。主人看不到也不能管理其他主人的受邀者与邀请。只做后台接口，界面由「页面接入我的受邀者与邀请勾选」负责。

## 依据

- `docs/usage-and-ui.md` § Decided for the owner model：D15/D16、T18（移除受邀者删账号与会话、意见保留；作废未使用邀请）。
- 任务 404 后的现状（先读代码再动手）：`users.inviter_id` 标记受邀者的邀请人；`users.access`（'all' 旧式／'listed' 按勾选）；`edit_grants`；`invite_edits`；`PATCH /api/invitees/<uid>` 已存在（追加/收回，404 文案「找不到这个受邀者」）；`invite_lookup` 返回 used/expires/created_by；`invite_status`/`invite_redeem` 的文案「邀请链接不存在／已被使用／已过期」。
- `PERMISSIONS` 表与 `do_GET/do_POST/do_PATCH` 的路由写法照现有分支添加；`do_DELETE` 若不存在则新增（参照 do_PATCH）。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补三个新接口两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/405/checks.json`、本文件、任何页面文件、`edits/`、认证门、注册/登录/改名改密/归属守卫/邀请勾选的现有行为 |

## 步骤

1. **库**（`Store.__init__`，PRAGMA 查列守卫）：`invites` 补 `revoked INTEGER`（可空）。
2. **权限表**（`PERMISSIONS` 加三行）：
   - `("GET", ["api", "invitees"], ("owner",))`
   - `("DELETE", ["api", "invitees", "*"], ("owner",))`
   - `("POST", ["api", "invites", "*", "revoke"], ("owner",))`
   `is_public` 不动（revoke 不是公开端点）。
3. **路由**：`do_GET` 加 `segs == ["api", "invitees"]` → `invitees_list()`；`do_DELETE`（新增方法，照 do_PATCH 的门与解析写法）匹配 `["api", "invitees", "*"]` → `invitee_remove(segs[2])`；`do_POST` 在 invites 分支里加 `len(segs) == 4 and segs[3] == "revoke"` → `invite_revoke(segs[2])`。
4. **列表** `invitees_list()`：`SELECT id, name, created, access FROM users WHERE inviter_id = 本人 ORDER BY created`；每人的可见剪辑：access='listed' → `edit_grants` 联 `edits` 取 id/title（过滤 archived=0）；access='all' → 本人名下全部未归档剪辑。返回 `{"invitees": [{"id", "name", "created", "access", "edits": [{"id", "title"}]}]}`。
5. **移除** `invitee_remove(uid_raw)`：uid 解析为整数，不合法或查无此人或 `inviter_id != 本人` → 404「找不到这个受邀者」；`DELETE FROM sessions WHERE user_id`、`DELETE FROM edit_grants WHERE user_id`、`DELETE FROM users WHERE id`；**comments 一律不动**（作者名已冗余存储）；invites 的 used_by 历史保留。返回 200 `{"ok": True}`。
6. **作废** `invite_revoke(token)`：按 token_hash 查邀请；不存在或 `created_by != 本人` → 404「找不到这条邀请」；`used` 非空 → 400「邀请链接已被使用」；已 revoked → 200 幂等；否则 `UPDATE invites SET revoked = now`，返回 200 `{"ok": True}`。
7. **状态与兑换加作废判定**：`invite_status` 与 `invite_redeem` 在「已被使用」之后、「已过期」之前加：revoked 非空 → 410「邀请链接已失效」。`invite_lookup` 的 SELECT 加 revoked 列（注意调用处按位取值的下标同步更新）。
8. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改认证门、注册/登录/改名改密、归属守卫、邀请勾选与追加收回的现有行为；未作废邀请的状态与兑换流程不变。
- 不做任何页面改动；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/405
```

三项检查（`check_invitees.py`，临时数据文件夹，不需要样片和 node）：

- `list`（标准「实现我的受邀者列表与移除」的列表部分）：列表恰为我的两位受邀者，勾选式可见剪辑恰为勾选那条、旧式为全部，条目含 id/created/access 与剪辑标题；别家主人的受邀者不出现；受邀者/Agent 403、匿名 401。
- `remove`（标准的移除部分）：移除后受邀者会话立即 401、再登录 401、列表不再有其人；其已发送意见保留且作者名不变；重复移除 404；别家受邀者与未知编号 404；受邀者/Agent 403、匿名 401。
- `revoke`（标准「实现邀请作废」）：作废后状态与兑换都 410「邀请链接已失效」；重复作废幂等 200；已使用的邀请作废被拒 400「邀请链接已被使用」；未知与别家邀请 404；受邀者/Agent 403、匿名 401。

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
python <stride-toolbox>/scripts/run_checks.py .stride/404
```

其中 384 的 `roles` 与 389 需要本机样片 `edits/ai-talk-sample` 和 node。现有检查不使用作废功能，邀请状态与兑换语义不变，应原样通过；若有不过，停下报告，不要改检查。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准（1458、1459），用中文写结论（每条标准验证了什么、看到了什么；不写命令名与通过数），登记产出（`tools.stride.add_output_directory`，directory 为项目根目录，clear_first），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。Git：任务分支提交（标题带「任务 405」），push，开合并请求目标 main，不自己合并。