# 交接单：任务 386（实现新建与整理剪辑（后台））

## 执行规则

- 只做本交接单写的事。遇到这里没定的事（要选方案、要猜接口），停下在对话里报告，不要自己决定。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。`check_auth.py` 的 `roles` 断言已由高级档放宽（理由见「验证」），执行者不动它。
- 检查不过最多修两轮；还不过就停下报告做了什么、哪里不过。

## 目标

后台支持主人整理剪辑：只填名字就能新建一条「规划中」的空剪辑（视频和分镜之后由 Agent 上传补上），主人网页与 Agent 命令两条路都能新建；能改名、置顶、取消置顶、归档和找回。剪辑列表默认不含已归档，也没有任何「显示已归档」的开关（用户 2026-12-03 去掉）；找回已归档的剪辑由命令完成。置顶的排最前，其余按最近修改排序。归档不删除视频、截图和意见。只做后台与命令，页面接入由任务 395 负责。

## 依据

- `docs/usage-and-ui.md`：D5（新建只问名字，起始「规划中」，视频和分镜之后由 Agent 上传）、T7（`status`/`created`/`updated` 沿用阶段 1）、「Several edits」的 Housekeeping（改名、置顶、归档可找回、最近优先）。
- 任务 384 产出（已验收）：`server/app.py` 的权限表已登记本任务三个路径——`POST /api/edits`（owner、agent）、`PATCH /api/edits/*`（仅 owner）、`POST /api/edits/*/restore`（owner、agent），见 `server/app.py` 的 `PERMISSIONS`。本任务只实现 handler，**不改权限表**；门已放行，现在落到 404。
- 任务 389 产出（已验收）：`edits` 表已有 `pinned`、`archived` 列（默认 0）；`GET /api/edits` 现排序 `updated DESC, id ASC`；`PUT /api/edits/<id>/data` 存在即更新、缺省保留原值；`GET /api/edits/<id>` 返回 `{id,title,status,created,updated,edit}`。本任务在其上改，不重写。
- 任务 385 产出（已验收）：意见存在 `comments` 表，按 `edit_id` 关联；归档不动这张表。
- 现有 `tools/sbw.py`：子命令 `push`、`wait`；口令按 `SBW_TOKEN` ＞ `SBW_TOKEN_FILE` ＞ `tools/sbw-token.txt` 解析；错误走 `die()`（中文 stderr、退出码 1）。新子命令沿用同一套。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py` |
| 修改 | `tools/sbw.py` |
| 修改 | `server/README.md`（补新接口与两个新命令的英文说明，保持简短） |
| 修改 | `DEVLOG.md`（最前面加一条中文记录：改了什么／为何／涉及） |
| 不动 | `.stride/toolbox/`、`.stride/386/checks.json`、本文件、`index.html`、`edit.html`、`home.js`、`edits/` 下任何文件、`PERMISSIONS` 表 |

## 步骤

1. **新建接口** `POST /api/edits`（`do_POST` 里 `segs == ["api","edits"]` 分支）：
   - 体 `{"title": ...}`；`title` 转字符串去首尾空白后非空，否则 400 `{"error":"请填剪辑名字"}`。其余字段一律忽略。
   - 编号由服务器生成：`"edit-" + secrets.token_hex(4)`（8 位十六进制，符合现有 `EDIT_ID_RE`）；若已存在则重新生成，直到不冲突。
   - 插入 `edits` 行：`status="规划中"`，`created=updated=today()`（现有函数，本地时区 `YYYY-MM-DD`），`pinned=0`、`archived=0`。**不写 `edit.json`**——空剪辑没有内容，`GET` 时 `edit` 为 `null`，列表里 `duration=null`、`shot_count=0`（现有逻辑已如此）。
   - 返回 200，体与 `GET /api/edits/<id>` 相同（见第 4 步的新字段）。
2. **整理接口** `PATCH /api/edits/<id>`（`do_PATCH` 里 `segs[:2]==["api","edits"] and len(segs)==3` 分支，放在现有 comments 分支之外）：
   - 编号先过 `EDIT_ID_RE`（不符 400 `{"error":"剪辑编号不合法"}`），再查存在（不存在 404 `{"error":"找不到这条剪辑"}`）。
   - 体只认三个字段：`title`（字符串，去空白后非空，否则 400 `{"error":"请填剪辑名字"}`）、`pinned`、`archived`（必须是 JSON 布尔，否则 400 `{"error":"参数不合法"}`）。三个都没有（含空体、只有未知字段）→ 400 `{"error":"没有要改的内容"}`。
   - `title`：更新 `edits.title`；若 `edit.json` 已存在，把其中 `title` 一并改成新名字后写回（用现有 `read_edit_json`/`write_edit_json`）；不存在则只改库。
   - `pinned`：只改 `pinned` 列（0/1），**不动 `updated`**——置顶是摆放偏好，不算内容修改。
   - `archived`：改 `archived` 列（0/1）。归档与取消归档都不删除任何文件、任何媒体、任何意见。
   - `updated` 规则：体里出现 `title` 或 `archived` 就把 `updated` 设为 `today()`；只改 `pinned` 则保持原值。
   - 返回 200，体与 `GET /api/edits/<id>` 相同。
3. **找回接口** `POST /api/edits/<id>/restore`（`do_POST` 里 `len(segs)==4 and segs[3]=="restore"` 分支）：
   - 编号校验与存在检查同上（400／404）。体忽略。
   - 已归档：`archived=0`、`updated=today()`。未归档：不改任何字段，直接 200（幂等）。
   - 返回 200，体与 `GET /api/edits/<id>` 相同。
4. **列表与单条**：
   - `GET /api/edits`：只取 `archived=0`，排序 `ORDER BY pinned DESC, updated DESC, id ASC`。不读任何查询参数——没有「显示已归档」开关，`?archived=1` 之类一律无效。每个条目在现有字段外加 `"pinned": true/false`。
   - `GET /api/edits/<id>`：加 `"pinned"`、`"archived"` 两个布尔字段；已归档的剪辑单条仍可读（200），数据都在，找回命令和意见页还要用。
5. **命令**（`tools/sbw.py`，沿用现有口令解析、`--server` 与 `die()`）：
   - `new --title <名字>`：`POST /api/edits`。成功 stdout **只打印新剪辑编号这一行**（供脚本捕获，同 `create-agent-token` 的做法）；失败中文 stderr、退出码非 0（错误里带后台返回的文案）。
   - `restore <剪辑编号>`：`POST /api/edits/<id>/restore`。成功打印「已找回剪辑 <编号>」；失败中文 stderr、退出码非 0。
   - 需要一个 `post_json` 辅助（照现有 `put_json` 写，方法换 POST）。`push`、`wait` 行为不变。
6. `server/README.md` 与 `DEVLOG.md` 按「路径」表更新。

## 限制

- 不改 `PERMISSIONS` 表、认证门、现有 `push`/`wait`/意见/上传接口的行为。
- 不实现改镜头、审阅、再次提交（任务 387、390），它们过门后仍 404。
- 不做任何页面改动（任务 395）；不引入第三方包；不部署到线上。
- 不提交口令、数据文件夹、视频或截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json` 与本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/386
```

三项检查（`check_edits.py`，临时数据文件夹，不需要样片和 node）：

- `create` → 标准 1377：只填名字得到「规划中」、当天日期、无内容的剪辑并进列表；空名拒绝；受邀者 403、匿名 401；`sbw.py new` 打印编号、空名报错；之后 Agent 用现有上传接口补分镜、视频、截图都能成功并读回。
- `organize` → 标准 1378：改名后列表与 `edit.json` 都是新名字且排到最近修改最前；置顶最前、多条置顶内部仍按最近修改、取消置顶回到原位；置顶不动修改日期；空体／空名／非布尔拒绝；仅主人可改。
- `archive` → 标准 1379：归档后所有身份、带任何查询参数的列表都不含它；单条、视频、截图、意见、磁盘文件全在；`sbw.py restore` 与接口找回后回到列表最前；未归档找回幂等；受邀者 403、匿名 401。

三条标准全覆盖，无 uncovered。

**回归**（仍须全过）：

```
python <stride-toolbox>/scripts/run_checks.py .stride/389
python <stride-toolbox>/scripts/run_checks.py .stride/384
python <stride-toolbox>/scripts/run_checks.py .stride/385
```

其中 `roles` 需要本机样片 `edits/ai-talk-sample` 和 node。

**已做的检查脚本改动（高级档完成，执行者不再动）**：`check_auth.py` 的 `roles` 原来断言 `POST /api/edits`、`PATCH /api/edits/<id>`、`POST /api/edits/<id>/restore` 对主人／Agent 恰好返回 404（当时 handler 未实现，只验权限门放行）。本任务实现后这三个端点会变 200，原断言必挂。已把这三条放宽为「200 或 404 均可」（即过门即可），匿名 401、受邀者 403、Agent 改名 403 的判定一律不变；其余后续任务路径（改镜头、审阅、再次提交）仍要求恰好 404。该检查验证的是权限矩阵而非 handler 是否存在，放宽后判定力不减，且实现前后都能跑。389、385 的检查脚本未动。

## 收尾

按 `stride-workbench` 执行者流程：勾选 `passed_criteria`，用中文写结论（每条标准验证了什么、看到了什么，不写命令名与通过数），登记产出（`server/` 与 `tools/` 所在目录），`submit_task`；`agent_auto` 落在 `awaiting_agent` 就 `approve_task`。