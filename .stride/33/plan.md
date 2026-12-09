# 交接单：任务 438（卡片 33，页面接入成员级别、剪辑侧成员面板与 Agent 成员）

## 执行规则

- 只做本交接单写的事。没定的事停下报告，不要猜。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新已跟踪的其他 `check-result.json`，收尾前 `git checkout --` 还原；未跟踪回归产物不提交。

## 目标

把成员能力做进正式页面：设置页受邀者详情与分镜页「成员」面板都能切换可查看/可审阅、踢出成员，立即生效；可审阅成员在分镜页看得到审阅条并能写意见，可查看成员纯只读（无审阅条、意见输入禁用）；设置页能添加 Agent 成员（名字＋回调地址＋勾选剪辑），显示各自回调地址与密钥可复制，删除 Agent 有确认且立即失效。

## 依据

- 原型 `.stride/19/prototype/`：members.js（成员面板 .memp/[data-kick]/[data-kick-agent]、级别 seg）、settings.js（受邀者详情级别、Agent 添加/回调/密钥/删除）。视觉与 data-* 照它。
- 后台已就绪：#31 `GET/PATCH/DELETE /api/edits/<id>/members[/<uid>]`（列成员/改级别/踢出）；#32 `GET/POST/PATCH/DELETE /api/agents`（Agent 增删改查、回调地址/密钥）；#22/#23 受邀者与邀请。
- 现有页面：#26 受邀者区（[data-act=toggle] 详情、input[data-edit]）、#25 设置页骨架、分镜页 #rbar 审阅条（主人可见）、意见输入。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `api.js`（SBW.editMembers / setMemberLevel / kickMember / agents / addAgent / removeAgent） |
| 修改 | `index.html`（分镜页加 #mem-open/#mem-mask/#mem-body；设置页加 Agent 区 #ag-add/#ag-name/#ag-url/#ag-edits/#ag-save、Agent 行 [data-agent-id]、[data-act=remove-agent]；受邀者详情加级别 seg [data-level]） |
| 修改 | `home.js`（受邀者详情级别 seg；Agent 区渲染/添加/删除） |
| 修改 | `edit.js`/`medit.js`（成员面板渲染/级别/踢出；按级别显示审阅条与意见输入） |
| 修改 | `edit.css`/`m-edit.css`/`home.css`/`m-home.css`（成员面板/Agent 区/级别 seg 样式照原型） |
| 修改 | `DEVLOG.md` |
| 不动 | 后台 server/、sw.js、原型、`.stride/toolbox/`、checks.json、本文件、缓存区行为 |

## 步骤

1. api.js 加上述 SBW 方法（对应后台路由）。
2. 分镜页：主人可见 #mem-open（带人数）→ #mem-mask/#mem-body 列主人＋人类成员＋Agent；人类行级别 seg `[data-level="view"/"review"]`（aria-pressed 或 class on 标当前）＋ `[data-kick]`；Agent 行 `[data-kick-agent]`；踢出弹 #cf-mask 确认（#cf-ok）。改级别/踢出调后台后刷新。
3. 按级别渲染：当前身份对该剪辑 level=review 或 owner → 显示 #rbar 审阅条＋意见输入可用；level=view → 隐藏 #rbar、意见输入禁用（或隐藏）并示「只能看」。
4. 设置页受邀者详情（#26 的 [data-act=toggle] 展开区）加级别 seg `[data-level]`，调 setMemberLevel 后刷新。
5. 设置页 Agent 区：#ag-add 展开表单（#ag-name/#ag-url/#ag-edits 勾选我的剪辑/#ag-save）；添加后列 Agent 行 [data-agent-id] 显示回调地址＋密钥（可复制按钮）；[data-act=remove-agent] 弹确认删除。
6. 样式照原型移植；DEVLOG 更新。

## 限制

- 不改后台/sw.js/原型/缓存区；不引入第三方包；不部署。
- 不提交口令/数据/视频/截图。
- 不改 `.stride/toolbox/`、checks.json、本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/33
```

两项（`check_page_members.py`，真实服务器＋无头 Edge）：
- `manage`（1515/1516）：设置详情改级别显示选中；分镜成员面板列人类＋改级别＋踢出（确认后受邀者清空）；添加 Agent 显示回调、删除确认后消失；无脚本错误。
- `access`（1515）：可审阅受邀者见审阅条＋能写意见；可查看受邀者无审阅条＋意见输入禁用。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`、`.stride/25`、`.stride/26`、`.stride/27`、`.stride/28`、`.stride/29`。需样片+node 的本机都有。不过停下报告，不要改检查。

## 收尾

勾选 1515、1516；add_note 中文结论；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 438」）、push、开合并请求 --base main，不自己合并。