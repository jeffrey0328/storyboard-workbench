# 交接单：任务 408（卡片 26，页面接入受邀者管理与邀请勾选）

## 执行规则

- 只做本交接单写的事。没定的事停下报告，不要猜。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新已跟踪的其他 `check-result.json`，收尾前 `git checkout --` 还原；未跟踪回归产物不提交。

## 目标

设置页加受邀者区：列出我邀请的人（名字、ID、「权限管理」按钮），点开详情勾选/取消对方可见剪辑（追加收回立即生效），移除受邀者有确认。生成邀请链接先弹勾选窗（只列我自己的剪辑，至少勾一条），受邀者兑换后只看到勾选的剪辑。不做邀请链接管理。成员级别切换/剪辑侧面板/Agent 添加不在本任务（#33）。

## 依据

- 已验收原型 `.stride/19/prototype/`：settings.js 受邀者列表/详情/移除、app.js 邀请勾选窗（#pick-mask/#pick-list/#pick-go/#invite）。视觉与 data-* 选择器照它。
- 后台已就绪：`GET /api/invitees`（我的受邀者+可见剪辑）、`PATCH /api/invitees/<uid>` {edits}（整体替换）、`DELETE /api/invitees/<uid>`（移除）、`POST /api/invites` {edits}（勾选邀请）。
- 现有页面：#25 已加 #settings/#m-settings 与账号区；ui.js show/openSettings；api.js SBW。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `api.js`（SBW.invitees / setInviteeEdits / removeInvitee / createInvite(edits)） |
| 修改 | `index.html`（设置页加受邀者区容器；邀请勾选窗 #pick-mask/#pick-list/#pick-err/#pick-go/#pick-x；确认窗 #cf-mask/#cf-ok/#cf-x；#invite 链接区） |
| 修改 | `home.js`（受邀者列表/详情/移除逻辑；邀请勾选窗逻辑；生成后写 #invite.dataset.token，电脑另显 #inv-link） |
| 修改 | `home.css`/`m-home.css`（受邀者区与勾选窗样式照原型） |
| 修改 | `DEVLOG.md` |
| 不动 | 后台 server/、分镜页、原型、`.stride/toolbox/`、checks.json、本文件、#25 账号区行为 |

## 步骤

1. **api.js**：`invitees: () => request('invitees')`；`setInviteeEdits: (uid, edits) => request('invitees/'+uid,'PATCH',{edits})`；`removeInvitee: uid => request('invitees/'+uid,'DELETE')`；`createInvite: edits => request('invites','POST',{edits})`。
2. **index.html**：#settings/#m-settings 账号区下加受邀者区 `<div id="inv-list">`/`<div id="m-inv-list">`；加邀请勾选窗与确认窗（结构照原型，id 如上）。头像菜单加「生成邀请链接」#mk-invite（手机 #m-mk-invite）。
3. **home.js**：
   - openSettings 时渲染受邀者列表：每行名字+ID+`<button class="ghost mtoggle" data-act="toggle" data-id="<uid>">权限管理</button>`；点开详情渲染该受邀者可见剪辑勾选 `input[data-edit="<editid>"]`（我的剪辑全列，勾选项=其可见），change 时调 setInviteeEdits 整体替换并刷新；详情内 `<button class="mdanger" data-act="remove" data-id>移除这位受邀者</button>` 点击弹 #cf-mask 确认，#cf-ok 调 removeInvitee 并刷新列表。
   - #mk-invite 打开 #pick-mask，列我自己的剪辑 `input[data-edit]`；#pick-go 至少勾一条否则 #pick-err 提示；调 createInvite(ids)，成功后 `#invite.dataset.token=token`，电脑显示 #inv-link 链接、手机 toast；关闭勾选窗。
4. **样式**照原型 settings.css 的受邀者/勾选窗部分移植到 home.css/m-home.css。
5. **DEVLOG** 更新。

## 限制

- 不做成员级别 seg、剪辑侧成员面板、Agent 添加（#33）；不做邀请链接管理；不改后台/分镜页/原型；不引入第三方包；不部署。
- 不提交口令/数据/视频/截图。
- 不改 `.stride/toolbox/`、checks.json、本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/26
```

两项（`check_page_invitees.py`，真实服务器＋无头 Edge）：
- `desktop`（1463/1464）：勾选窗只勾 e1 生成邀请→兑换后受邀者只见 e1；设置页受邀者行有权限管理；详情 e1 勾/e2 不勾；勾 e2 立即生效、取消 e1 立即生效；移除有确认、列表清空、受邀者会话 401；无脚本错误。
- `phone`：390 宽同流程（m-settings/m-inv-list，勾选窗共用）。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`、`.stride/25`。需样片+node 的本机都有。不过停下报告，不要改检查。

## 收尾

勾选 1463、1464；add_note 中文结论；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 408」）、push、开合并请求 --base main，不自己合并。