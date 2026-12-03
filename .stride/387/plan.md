# 交接单：任务 387（实现改镜头的保存（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。`check_auth.py` 的 `roles` 里改镜头端点的空桩断言已由高级档放宽（理由见「验证」），执行者不动它。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

后台接收主人在页面里对某一个镜头起止秒数的改动并保存：重新读取剪辑内容就是新值，其他镜头以及字幕、卡片、音效点、停顿标记一律不变，「最近修改」变成当天。不合理的改动（起点不早于终点、超出视频长度、与其他镜头重叠）不保存，返回中文原因。受邀的人和 Agent 都不能改镜头。只做后台接口；页面接入与撤销由任务 396 负责，后台不做撤销。

## 依据

- `docs/usage-and-ui.md`：「Editing inside the page」——页面里只改镜头起止秒数，改动自动保存；D6——改错只靠页面内撤销，没有版本历史（撤销是页面行为，后台不管）；「暂缓」——调序、新增、删除镜头已去掉（用户 2026-12-02），本任务不做；T7——`status`/`created`/`updated` 沿用阶段 1。
- 任务 384 产出（已验收）：`server/app.py` 的 `PERMISSIONS` 已登记 `PUT /api/edits/*/shots/*` 仅 owner（第 46 行），见 `.stride/384/plan.md` 权限表。本任务只实现 handler，**不改权限表**；门已放行，现在落到 404。
- 任务 389 产出（已验收）：剪辑内容存 `edits/<id>/edit.json`，结构见 `edits/README.md`——`D` 是视频长度秒数，`shots` 数组每项 `{id, s, e, form, pip?, title, on, items?, sub, why, frames}`，另有 `cards`、`sfx`、`cuts`、`subs`。读写用现有 `Store.read_edit_json` / `write_edit_json`（先写临时文件再改名）；`GET /api/edits/<id>` 返回 `{id,title,status,created,updated,pinned,archived,edit}`；`today()` 给本地时区当天日期。
- 任务 385 产出（已验收）：意见按镜头的 **0 基数组下标** 引用镜头（`comments.shot` 是整数下标，唤醒输出「镜头 2」即下标 2）。本任务的镜头编号沿用同一套：URL 里的 `<镜头>` 是 `shots` 数组的 0 基下标，不是 `shots[].id`。
- 任务 386 产出（已验收）：handler 的写法与错误文案风格（`check_edit_id`、固定中文错误、成功返回与单条读取相同的体、内容修改把 `updated` 设为当天）。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `server/README.md`（补改镜头接口的英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录：改了什么／为何／涉及） |
| 不动 | `tools/sbw.py`（本任务不加命令）、`.stride/toolbox/`、`.stride/387/checks.json`、本文件、`index.html`、`edit.html`、`home.js`、`edits/` 下任何文件、`PERMISSIONS` 表 |

## 步骤

1. **路由**：`do_PUT` 里现有 `segs[:2]==["api","edits"] and len(segs)>=4` 分支内，加 `segs[3]=="shots" and len(segs)==5` → 新方法 `put_shot(edit_id, segs[4])`。其余路径行为不变。
2. **校验链**（按此顺序，错误文案固定；任何一步拒绝都**不写文件、不改库**）：
   1. `check_edit_id(edit_id)`：编号不符 `EDIT_ID_RE` → 400 `{"error":"剪辑编号不合法"}`；剪辑不存在 → 404 `{"error":"找不到这条剪辑"}`。
   2. 镜头段必须是十进制非负整数字符串（`re.fullmatch(r"\d+", seg)`），否则 400 `{"error":"镜头编号不合法"}`；按 `int` 解析为下标 `n`。
   3. 读 `edit.json`：为 `None`、不是 dict、`shots` 不是 list、或 `n >= len(shots)` → 404 `{"error":"找不到这个镜头"}`（只填名字新建、还没补内容的剪辑也走这里）。
   4. `D = edit.get("D")` 必须是 int/float（排除 bool），否则 400 `{"error":"这条剪辑还没有视频长度"}`。
   5. 体用 `read_json_body()`：`s` 与 `e` 都必须出现且是 int/float（排除 bool）、有限（`math.isfinite`），否则 400 `{"error":"参数不合法"}`。其余字段一律忽略。
   6. `s < 0` → 400 `{"error":"起点不能小于 0"}`。
   7. `s >= e` → 400 `{"error":"起点必须早于终点"}`。
   8. `e > D` → 400 `{"error":"终点超出视频长度"}`（`e == D` 允许）。
   9. 重叠：对每个下标 `j != n`、且其 `s`/`e` 都是 int/float（排除 bool）的镜头，若 `s < shots[j]["e"]` 且 `shots[j]["s"] < e` → 400 `{"error":"与镜头 %d 重叠" % j}`（`j` 是 0 基下标，按数组顺序取第一个冲突的；数据里 s/e 不是数字的镜头跳过不比）。
3. **保存**：只改 `shots[n]` 的 `s` 和 `e` 两个键（原键原位更新，值按收到的数字原样存，不取整），该镜头其余键、其他镜头、`cards`/`sfx`/`cuts`/`subs`/`D`/`title` 全部不动；`write_edit_json` 写回；`UPDATE edits SET updated = today() WHERE id = ?` 并提交。即使新值与旧值相同也照常保存并刷新日期。
4. **返回**：200，体与 `GET /api/edits/<id>` 相同（直接 `return self.get_edit(edit_id)`）。
5. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不做调序、新增、删除镜头（用户暂缓项）；不做撤销（任务 396 在页面做）；不改卡片文字、字幕、音效点的任何接口。
- 不改 `PERMISSIONS` 表、认证门、现有上传/意见/整理/找回接口的行为；不给 `tools/sbw.py` 加子命令。
- 不要求镜头数组按时间排序：只要不重叠，把某镜头改到别的空隙里是允许的（数组顺序不动）。
- 不做任何页面改动（任务 396）；不引入第三方包；不部署到线上。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/387
```

两项检查（`check_shots.py`，临时数据文件夹，不需要样片和 node）：

- `save` → 标准 1380：主人把某镜头起止改成新值后，接口返回与重新读取都是新值，磁盘上的 `edit.json` 也是；其他镜头、该镜头其余字段、字幕、卡片、音效点、停顿标记逐一比对不变；「最近修改」变成当天、创建日期不变、列表条目同步；整数秒、边界相接（起点等于上一镜终点、终点等于视频长度）都允许。
- `reject` → 标准 1382：起点不早于终点、超出视频长度、起点为负、与前后镜头重叠的改动都返回对应中文原因且不保存（内容与修改日期保持原样）；缺字段、非数字、布尔值拒绝；镜头编号不合法、下标越界、剪辑不存在、空剪辑各有对应错误；受邀者 403、Agent 403、匿名 401，内容都不变。

两条标准全覆盖，无 uncovered。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/389
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
python <stride-toolbox>/scripts/run_checks.py .stride/386
```

其中 `roles` 需要本机样片 `edits/ai-talk-sample` 和 node。

**已做的检查脚本改动（高级档完成，执行者不再动）**：`check_auth.py` 的 `roles` 原来断言 `PUT /api/edits/<id>/shots/0` 对主人恰好返回 404（当时 handler 未实现，只验权限门放行）。本任务实现后该端点会变 200（或合理的 400），原断言必挂。已把这一条放宽为「200、400 或 404 均可」（即过门即可），请求体同步改成本任务定的 `{"s":0,"e":1}`；匿名 401、受邀者 403、Agent 403 的判定一律不变，其余后续任务路径（审阅、再次提交）仍要求恰好 404。该检查验证的是权限矩阵而非 handler 是否存在，放宽后判定力不减，且实现前后都能跑。389、385、386 的检查脚本未动。

## 收尾

按 `stride-workbench` 执行者流程：勾选 `passed_criteria`，用中文写结论（每条标准验证了什么、看到了什么，不写命令名与通过数），登记产出（`server/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。