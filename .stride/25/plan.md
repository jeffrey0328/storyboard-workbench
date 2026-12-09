# 交接单：任务 407（卡片 25，页面接入设置页与账号自助）

## 执行规则

- 只做本交接单写的事。没定的事停下报告，不要猜。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新其他任务文件夹的 `check-result.json`，收尾前 `git checkout --` 还原，不提交。

## 目标

头像菜单加「设置」入口，进入设置页；设置页含账号自助区：改显示名字、改密码，真实接后台、错误中文提示；改密后当前会话保持（刷新仍登录）。电脑与手机两套版面照已验收原型。缓存管理区与主人（受邀者/Agent）专区本任务不做（后续任务加），设置页先只放账号区与返回。原有登录/首页/分镜不变。

## 依据

- 已验收原型 `.stride/19/prototype/`（settings.js/settings.css 的设置页骨架、账号区、返回按钮、手机 m-settings）。视觉照它。
- 后台（任务 403 已合并）：`PATCH /api/auth/me` {name} → 200 {user:{name,role}}，重名 400「这个名字已经有人用了」、空 400「请填显示名」；`POST /api/auth/password` {old_password,new_password} → 200 {ok}，旧密码错 400「旧密码不对」、新密码短 400「密码至少 8 位」；改密吊销其他会话、保留当前。
- 现有页面：`ui.js` 的 show()/头像菜单 #menu、`index.html` 的 #menu 与手机 #m-menu、`api.js` SBW。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `api.js`（SBW.rename / SBW.changePassword） |
| 修改 | `index.html`（#menu 加 #mn-settings、#m-menu 加 #m-mn-settings；加 #settings / #m-settings 屏） |
| 修改 | `ui.js`（show 支持 settings；openSettings/closeSettings；菜单绑定） |
| 修改 | `home.js` 或新 `settings.js`（账号区逻辑；若新建 settings.js 需在 index.html 引入） |
| 修改 | `base.css`/新 `settings.css`、`m-edit.css` 或手机样式（设置页样式照原型） |
| 修改 | `DEVLOG.md` |
| 不动 | 后台 server/、分镜页脚本、原型 .stride/19/、`.stride/toolbox/`、checks.json、本文件 |

## 步骤

1. **api.js**：`SBW.rename = name => request('auth/me','PATCH',{name})`；`SBW.changePassword = (old_password,new_password) => request('auth/password','POST',{old_password,new_password})`。
2. **index.html**：#menu 内加 `<button id="mn-settings">设置</button>`（手机 #m-menu 加 #m-mn-settings）；新增 `<section id="settings" class="view off">` 与 `<section id="m-settings" class="m screen off">`，含返回 `#set-back`/`#m-set-back`、当前身份 `#st-who`/`#m-st-who`、账号区：名字输入 `#st-name`/`#m-st-name`＋错误 `#st-name-err`/`#m-st-name-err`＋保存 `#st-name-save`/`#m-st-name-save`；密码旧 `#st-pw-old`/`#m-st-pw-old`、新 `#st-pw-new`/`#m-st-pw-new`、错误 `#st-pw-err`/`#m-st-pw-err`、保存 `#st-pw-save`/`#m-st-pw-save`。样式照原型 settings.css。
3. **ui.js**：show() 的屏幕列表加 'settings'（电脑 #settings、手机 #m-settings）；`openSettings()` 读 me 填 #st-who 与 #st-name 当前值、show('settings')；`closeSettings()` 回 home；#mn-settings/#m-mn-settings onclick 关菜单＋openSettings；#set-back/#m-set-back onclick closeSettings。
4. **账号区逻辑**（settings.js 或 home.js）：保存名字→空则本地提示「请填显示名」，否则 SBW.rename，成功更新 #st-who/头像名/菜单名并清错误，失败把后台 error 写进 #st-name-err；保存密码→SBW.changePassword，成功清错误＋提示「密码已更新」，失败写 #st-pw-err。双前缀绑定。
5. **DEVLOG** 更新。

## 限制

- 不做缓存管理区、受邀者/Agent 专区（后续任务）；不改后台/分镜页/原型；登录/首页/新建流程不变；不引入第三方包；不部署。
- 不提交口令/数据/视频/截图。
- 不改 `.stride/toolbox/`、checks.json、本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/25
```

两项（`check_page_settings.py`，真实服务器＋无头 Edge）：
- `desktop`（标准 1462）：头像菜单进设置；空名字/重名中文报错；改名成功设置页显示新名；旧密码错/新密码短中文报错；改密成功无错误、刷新仍登录；用新名+新密码可再登录、旧密码 401；无脚本错误。
- `phone`：390 宽同流程（m-settings/m-mn-settings/m-st-*）。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`。需样片+node 的本机都有。不过停下报告，不要改检查。

## 收尾

勾选 1462；add_note 中文结论；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 407」）、push、开合并请求 --base main，不自己合并。