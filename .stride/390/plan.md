# 交接单：任务 390（实现提交审阅（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。`check_auth.py` 的 `roles` 里审阅／再次提交端点的空桩断言已由高级档放宽（理由见「验证」），执行者不动它。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

后台记住剪辑的状态并让它流转：只填名字新建的剪辑是「规划中」；Agent 改完用命令再次提交，剪辑变成「待审阅」；主人点通过变成「已通过」，点要求修改变成「返工中」，之后 Agent 再提交又回到「待审阅」。每次状态变化，剪辑的「最近修改」日期更新为当天；创建日期和剪辑内容一律不动。受邀的人不能提交，也不能通过或要求修改。只做后台接口与命令，页面接入由任务 394 负责。

暂缓（用户 2026-12-02 决定先去掉）：镜头上的待改／已改／通过标记，本任务不做，也不为它留接口。

## 依据

- `docs/usage-and-ui.md`：T6——新建为规划中；再次提交置待审阅；主人通过置已通过、要求修改置返工中；只有主人能通过或要求修改。T7——`status`/`created`/`updated` 沿用阶段 1，状态存中文（386 已如此）。D3——镜头状态标记暂缓。「How it is used」——审阅流程只有提交→通过／要求修改，没有渲染。
- 任务 384 产出（已验收）：`server/app.py` 的 `PERMISSIONS` 已登记 `POST /api/edits/*/review` 仅 owner、`POST /api/edits/*/submit` owner 和 agent（`server/app.py:48-49`），见 `.stride/384/plan.md` 权限表。本任务只实现 handler，**不改权限表**；门已放行，现在落到 404。
- 任务 386 产出（已验收）：`POST /api/edits` 新建即「规划中」、`created=updated=today()`、不写 `edit.json`；handler 的写法与错误文案风格——`check_edit_id`（400「剪辑编号不合法」／404「找不到这条剪辑」）、固定中文错误、成功返回与 `GET /api/edits/<id>` 相同的体、内容修改把 `updated` 设为 `today()`。`PUT /api/edits/<id>/data` 存在即更新、缺省保留原 status/created/updated（`put_data`），所以 Agent 补内容不会动状态。
- 任务 387 产出（已验收）：`put_shot` 的先校验后写、拒绝时不写文件不改库的模式，本任务沿用。
- 现有 `tools/sbw.py`：子命令 `push`、`wait`、`new`、`restore`；`post_json` 辅助已有；口令按 `SBW_TOKEN` ＞ `SBW_TOKEN_FILE` ＞ `tools/sbw-token.txt` 解析；错误走 `die()`（中文 stderr、退出码 1）。新子命令沿用同一套。
- 状态机两条守卫规则（高级档定的技术细节，与 `put_shot` 拒绝无长度剪辑、`restore` 幂等同一风格）：
  1. **提交要有内容**：`edit.json` 不存在或不是 dict（只填名字新建、还没补内容）时拒绝提交——没有内容的剪辑没什么可审。
  2. **审阅只对待审阅**：当前状态不是「待审阅」时拒绝通过／要求修改——通过和要求修改是对一次提交的答复，不能凭空审。
  提交本身不限当前状态：规划中、待审阅（重复提交）、已通过、返工中都可以提交，一律置「待审阅」。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `tools/sbw.py` |
| 修改 | `server/README.md`（补两个新接口与新命令的英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录：改了什么／为何／涉及） |
| 不动 | `.stride/toolbox/`、`.stride/390/checks.json`、本文件、`index.html`、`edit.html`、`home.js`、`edits/` 下任何文件、`PERMISSIONS` 表、认证门、现有接口与 `push`/`wait`/`new`/`restore` 命令的行为 |

## 步骤

1. **路由**（`server/app.py` 的 `do_POST`）：在现有 restore 分支之后加两个分支（都在 `segs[:2]==["api","edits"] and len(segs)==4` 下）：
   - `segs[3]=="submit"` → 新方法 `submit_edit_handler(segs[2])`
   - `segs[3]=="review"` → 新方法 `review_edit_handler(segs[2])`
   其余路径行为不变。
2. **再次提交** `submit_edit_handler(edit_id)`（校验顺序固定，任何一步拒绝都**不改库**）：
   1. `check_edit_id(edit_id)`：400「剪辑编号不合法」／404「找不到这条剪辑」（现有方法，直接复用）。
   2. `data = self.store.read_edit_json(edit_id)`；`not isinstance(data, dict)` → 400 `{"error":"这条剪辑还没有内容"}`。
   3. `UPDATE edits SET status = '待审阅', updated = ? WHERE id = ?`，日期用现有 `today()`。**不写 `edit.json`**，内容一个字节都不动。
   4. 返回 `self.get_edit(edit_id)`（与单条读取相同的体）。请求体忽略（同 restore）。
3. **审阅** `review_edit_handler(edit_id)`（校验顺序固定，任何一步拒绝都**不改库**）：
   1. `check_edit_id(edit_id)` 同上。
   2. 体用 `read_json_body()`：`action` 必须恰好是字符串 `"approve"` 或 `"changes"`，否则（缺字段、空体、其他值、非字符串）400 `{"error":"参数不合法"}`。其余字段一律忽略。
   3. 查当前 `status`；不是 `"待审阅"` → 400 `{"error":"这条剪辑不是待审阅状态"}`。
   4. `"approve"` → `status='已通过'`；`"changes"` → `status='返工中'`。`UPDATE edits SET status = ?, updated = ? WHERE id = ?`，日期 `today()`。不写 `edit.json`。
   5. 返回 `self.get_edit(edit_id)`。
4. **命令**（`tools/sbw.py`）：加子命令 `submit <剪辑编号>`（位置参数，照 `restore` 写）：
   - `post_json(server, token, "/api/edits/%s/submit" % urllib.parse.quote(edit_id), {})`。
   - 成功 stdout 打印「已提交剪辑 <编号>，现在是待审阅」；失败走现有 `post_json` 的 `die()`（中文 stderr、带后台返回文案、退出码非 0）。
   - 文件头部用法注释补一行。`push`、`wait`、`new`、`restore` 行为不变。
5. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改 `PERMISSIONS` 表、认证门、现有接口的行为；`put_data` 保留状态的逻辑不动。
- 不做镜头上的待改／已改／通过标记（暂缓项），不留接口、不加字段。
- 不做任何页面改动（任务 394）；不引入第三方包；不部署到线上。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/390
```

两项检查（`check_review.py`，临时数据文件夹，不需要样片和 node），都覆盖标准 1388：

- `flow`：新建是「规划中」且无内容；Agent 补内容后状态不变、日期仍是旧值；`sbw.py submit` 后是「待审阅」、最近修改变当天、创建日期与内容（含磁盘 `edit.json`）不动；主人通过→「已通过」；Agent 再提交→回到「待审阅」（重复提交也可以）；主人要求修改→「返工中」且旧日期被更新为当天；主人也能提交；再提交→再通过，整圈走通；列表里的状态与日期同步。
- `reject`：受邀者提交／通过／要求修改 403，Agent 通过／要求修改 403，匿名 401；规划中直接审阅被拒；不合法的 action（缺字段、错值、非字符串）400「参数不合法」；已通过后再审被拒；空剪辑提交 400「还没有内容」；不存在／不合法编号 404／400；`sbw.py submit` 对不存在的剪辑报错退出、错口令 401 退出；所有拒绝都不改状态、日期与内容。

标准 1388 全覆盖，无 uncovered。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/389
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
python <stride-toolbox>/scripts/run_checks.py .stride/386
python <stride-toolbox>/scripts/run_checks.py .stride/387
```

其中 389 全部与 384 的 `roles` 需要本机样片 `edits/ai-talk-sample` 和 node。

**已做的检查脚本改动（高级档完成，执行者不再动）**：`check_auth.py` 的 `roles` 原来断言 `POST /api/edits/<id>/review` 对主人恰好 404、`POST /api/edits/<id>/submit` 对主人和 Agent 恰好 404（当时 handler 未实现，只验权限门放行）。本任务实现后：submit 会变 200；review 对主人可能 200，也可能 400（样片状态是规划中，触发「不是待审阅」守卫）。已把这两行放宽为「200/400/404 均可」（review，主人）与「200 或 404 均可」（submit，主人和 Agent），即过门即可；匿名 401、受邀者 403、Agent 审阅 403 的判定一律不变。该检查验证的是权限矩阵而非 handler 行为，放宽后判定力不减，实现前后都能跑。389、385、386、387 的检查脚本未动。

## 收尾

按 `stride-workbench` 执行者流程：勾选 `passed_criteria`，用中文写结论（每条标准验证了什么、看到了什么：状态怎么流转、日期怎么更新、对谁拒绝；不写命令名与通过数），登记产出（`server/` 与 `tools/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。