# 交接单：任务 419（卡片 31，实现成员两级权限与剪辑侧成员管理（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。
- 回归运行若刷新了其他任务文件夹里的 `check-result.json`，收尾前用 `git checkout --` 还原，不提交它们。

## 目标

每条剪辑的人类成员分两级：可查看（view）纯只读——能看片、看意见，不能写意见；可审阅（review）能写意见并对该剪辑通过/要求修改。新邀请勾选的授予默认可查看；现有受邀账号（旧式 access='all'）与已有勾选授予转为可审阅。每条剪辑有成员管理接口：列出成员、踢出成员、改人类成员级别，改动立即生效。只做后台接口，界面由「页面接入成员管理与 Agent 回调」负责。Agent 成员与回调由下一个任务做，本任务不涉及。

## 依据

- `docs/usage-and-ui.md` § Decided for members, levels and Agent callbacks：D19（两级含义）、T21（level 列与迁移、审阅权下放）、T22（剪辑侧成员接口）。
- 现状（先读代码再动手）：`edit_grants(user_id, edit_id)` 无 level；`users.access`（'all' 旧式／'listed' 按勾选）；受邀可见性在 `can_see_edit`/`list_edits`；意见写/发送在 `comment_post`/`comment_send_all`（经 `check_edit_for_comment`）；审阅 `review_edit_handler` 仅 owner（PERMISSIONS）；`guard_own_edit` 写归属守卫；`PATCH /api/invitees/<uid>` 整体替换授予（任务 404）。
- 检查脚本已由高级档更新（执行者不动）：`check_levels.py` 新增；`check_grants.py` select 模式改为「默认查看拒意见→升级可审阅→意见成功」；`check_auth.py` roles 的受邀审阅断言放宽为 200/400/403（门级）。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补两级权限与成员接口两句英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/31/checks.json`、本文件、任何页面文件、`edits/`、认证门、注册/登录/改名改密/归属守卫/邀请勾选的现有行为 |

## 步骤

1. **库**（`Store.__init__`，PRAGMA 查列守卫）：`edit_grants` 补 `level TEXT NOT NULL DEFAULT 'review'`（现有行自动为 review，即「现有勾选授予转为可审阅」）。
2. **新授予默认查看**：
   - `invite_redeem` 勾选式落授予时 INSERT 带 `level='view'`。
   - `PATCH /api/invitees/<uid>`（invitee_grants_replace）替换授予时 INSERT 带 `level='view'`。
   - 旧式受邀（access='all'）不落授予，能力见步骤 3。
3. **意见写权限**（`check_edit_for_comment` 或 comment_post/comment_send_all 的守卫处）：
   - owner/agent：不变。
   - invited：access='all' → 允许（旧式全权）；access='listed' → 查 `edit_grants.level`，'review' 允许，'view' 或无授予 → 403「这条剪辑你只能查看」。
   - 读意见（comment_list）不受级别限制，可见即可读。
4. **审阅权下放**：
   - `PERMISSIONS` 的 review 行改为 `("POST", ["api","edits","*","review"], ("owner","invited"))`。
   - `review_edit_handler` 在 `check_edit_id` 之后、状态校验之前加权限判定：本人是该剪辑 owner（`edits.owner_id == user_id`）→ 允许；invited 且（access='all' 且剪辑属邀请人，或 listed 且该剪辑授予 level='review'）→ 允许；否则 403「没有权限操作这条剪辑」。agent 仍被角色门 403。
5. **剪辑侧成员接口**（都先过角色门 owner，再过 `guard_own_edit`——别人的剪辑 403「没有权限操作这条剪辑」）：
   - `GET /api/edits/<id>/members` → `{"members":[{"id","name","kind","level"}]}`：主人 kind='owner'（level 省略或 null），人类成员 kind='human'、level 取授予值；按 created 排序。PERMISSIONS 加 `("GET", ["api","edits","*","members"], ("owner",))`。
   - `PATCH /api/edits/<id>/members/<uid>` 体 `{"level":"view"|"review"}`：level 不合法 400「参数不合法」；目标不是该剪辑的人类成员 404「找不到这个成员」；UPDATE 授予 level，返回 200 `{"ok":True,"level":…}`。PERMISSIONS 加 `("PATCH", ["api","edits","*","members","*"], ("owner",))`。
   - `DELETE /api/edits/<id>/members/<uid>`：目标是主人 400「不能移除主人」；不是成员 404「找不到这个成员」；DELETE 授予行，返回 200 `{"ok":True}`。PERMISSIONS 加 `("DELETE", ["api","edits","*","members","*"], ("owner",))`。
   - 路由：do_GET/do_PATCH/do_DELETE 按现有分支写法添加（members 分支在 comments 等之前匹配，注意 `["api","edits","*","members"]` 与 `["api","edits","*","members","*"]` 的段数）。
6. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改认证门、注册/登录/改名改密、归属守卫、邀请勾选与追加收回的现有行为；可见性（能看到哪些剪辑）不变，本任务只管「看到之后能做什么」。
- 不做 Agent 成员与回调（下一个任务）；不做任何页面改动；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/31
```

两项检查（`check_levels.py`，临时数据文件夹，不需要样片和 node）：

- `levels`（标准「实现两级权限」）：勾选邀请默认可查看——能读、写意见/发送 403「这条剪辑你只能查看」；升为可审阅后意见成功；主人提交后可审阅成员通过成功；查看级成员审阅 403「没有权限操作这条剪辑」但仍能读；旧式受邀仍能写意见与要求修改；Agent 审阅仍 403；主人提交/审阅不变。
- `members`（标准「实现剪辑侧成员管理」）：成员列表含主人与两位人类成员及级别；改级别立即生效（升级后能写意见）；非法级别 400；踢出后列表空、读取 403、成员列表更新；踢主人 400「不能移除主人」；未知成员 404「找不到这个成员」；别家主人管理 403；受邀/Agent 403、匿名 401。

**回归**（仍须全过）：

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
```

其中 3（roles）与 8 需要本机样片 `edits/ai-talk-sample` 和 node。注意：回归路径用看板编号文件夹（3=原384、4=385、5=386、6=387、9=390、8=389、20=402、21=403、22=404、23=405）。`check_grants.py`（22）与 `check_auth.py`（3）已按新模型更新，须在本任务实现后运行才会全过。若有不过，停下报告，不要改检查。

## 收尾

按 `stride-workbench` 执行者流程：勾选通过的标准（1491、1492），用中文写结论（每条标准验证了什么、看到了什么；不写命令名与通过数），登记产出（`tools.stride.add_output_directory`，directory 为项目根目录，clear_first），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。Git：任务分支提交（标题带「任务 419」），push，开合并请求目标 main，不自己合并。