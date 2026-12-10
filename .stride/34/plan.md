# 交接单：任务 439（卡片 34，成员管理整合＋剪辑侧添加成员＋头像设置＋两处修正）

## 执行规则

- 只做本交接单写的事。没定的事停下报告，不要猜。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新已跟踪的其他 `check-result.json`，收尾前 `git checkout --` 还原；未跟踪回归产物不提交。
- 头像图片只存服务器数据目录，绝不进 Git；不提交口令/数据/视频/截图。

## 目标

1. 设置页「受邀者」＋「Agent 成员」合并为一个「成员管理」区：一个列表同时列人类受邀者与 Agent（名字、ID 或 Agent 标记、权限管理按钮）；详情人类＝可见剪辑勾选＋级别＋移除，Agent＝可见剪辑勾选＋回调地址/密钥＋删除；一个「添加成员」入口可选「邀请人」或「添加 Agent」。
2. 分镜页成员面板加「添加成员」入口（邀请人/添加 Agent，预勾当前剪辑），添加后立即出现在面板。
3. 账号区加头像设置：上传/更换头像，存服务器数据目录，全局头像与成员列表显示该头像，刷新保留；未设置显示名字首字。
4. 修正：首页头像不遮挡「查看全部」（.avwrap 改回在流内、#open-all margin-left:auto，已在工作区改好 home.css）；正式站登录页隐藏「版面」切换（base.css 已加 html.server-page .lsw/.m-lsw{display:none}，保留这两处改动）。

## 依据

- 现有 #33 成员界面（home.js 受邀者区/Agent 区、edit.js 成员面板）、#25 账号区、api.js SBW。
- 后台已有：invitees/agents/edits members 路由（#22/#23/#31/#32）。头像需新增后台：`users.avatar` 列＋`PUT /api/auth/avatar`（收 base64 或 multipart，存 data/avatars/<uid>.png，限类型 png/jpeg/webp、限大小如 2MB）＋`GET /api/auth/avatar/<uid>`（登录可读）返回图片；未设置 404。
- 检查 `check_page_members.py`（manage/access）已按本任务更新选择器。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `server/app.py`（users.avatar 列、PUT/GET avatar 路由、静态 MIME png/jpeg/webp、avatars 目录） |
| 修改 | `api.js`（SBW.setAvatar / avatarUrl） |
| 修改 | `index.html`（设置页合并成员区 #member-list/#member-add/#add-mask/#add-human/#add-agent/#ag-form；账号区头像 #st-avatar/#st-avatar-file 及 m- 前缀；分镜页 #mem-add） |
| 修改 | `home.js`（统一成员列表/详情/添加 chooser；头像上传与显示） |
| 修改 | `edit.js`/`medit.js`（成员面板 #mem-add → chooser 预勾当前剪辑） |
| 修改 | `ui.js`（全局头像 #av-ch/#m-av-ch 有头像时显示 img） |
| 保留 | `home.css`/`base.css` 工作区已有两处修正 |
| 修改 | `home.css`/`m-home.css`/`edit.css`（成员区/chooser/头像样式） |
| 修改 | `DEVLOG.md` |
| 不动 | `.stride/toolbox/`、checks.json、本文件、原型、sw.js 缓存策略 |

## 步骤

1. 后台头像：users 补 avatar TEXT；PUT /api/auth/avatar 校验类型/大小、写 data/avatars/<uid>.<ext>、更新 users.avatar；GET /api/auth/avatar/<uid> 登录可读返回图片（Cache-Control 短）；未设置 404。avatars 目录随数据文件夹（迁移自带）。
2. 设置页合并：删掉独立受邀者区与 Agent 区，改 #member-list 统一渲染（人类 row data-member="u<uid>"、Agent row data-member="a<id>"，各带 [data-act=toggle]）；#member-add 开 #add-mask（#add-human/#add-agent）；#add-human 复用邀请勾选窗；#add-agent 开 #ag-form（#ag-name/#ag-url/#ag-edits/#ag-save）。详情展开同 #33（人类 input[data-edit]+[data-level]+[data-act=remove]；Agent input[data-edit]+回调/密钥+[data-act=remove-agent]）。
3. 分镜页 #mem-add → #add-mask，邀请人/添加 Agent 均预勾当前剪辑。
4. 移除语义区分：设置页成员管理移除＝整体移除（人类 DELETE /api/invitees/<uid>、Agent DELETE /api/agents/<id>，移除后对方完全无法访问我的主页/剪辑）；分镜页成员面板移除＝仅移除当前剪辑授予（人类 DELETE /api/edits/<id>/members/<uid>、Agent 用 PATCH /api/agents/<id> 去掉本剪辑），成员全局仍存在。两处均弹 #cf-mask 确认。
5. 账号区头像：#st-avatar 预览（img 或首字）、#st-avatar-file change → 读文件 base64 → SBW.setAvatar → 刷新预览与全局头像；手机同。
6. 全局头像：ui.js 渲染 #av-ch/#m-av-ch 时若 me.avatar 有值显示 <img src=avatarUrl>，否则首字。
7. 保留 home.css/base.css 两处修正；DEVLOG 更新。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/34
```

`check_page_members.py`：
- `manage`（1517/1518/1519/1520）：设置统一列表有人类 row；添加成员→添加 Agent→填表保存→Agent row 出现、详情见回调、删除确认；人类详情改级别；分镜成员面板有添加入口且邀请人预勾当前剪辑；上传头像后预览与全局头像显示 img、刷新保留；桌面头像与查看全部不重叠；正式站 lsw 隐藏。
- `access`（1517）：可审阅见审阅条能写意见、可查看纯只读（同 #33）。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`、`.stride/25`、`.stride/26`、`.stride/27`、`.stride/28`、`.stride/29`、`.stride/33`。需样片+node 的本机都有。不过停下报告，不要改检查。

## 收尾

勾选 1517、1518、1519、1520；add_note 中文结论；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 439」）、push、开合并请求 --base main，不自己合并。