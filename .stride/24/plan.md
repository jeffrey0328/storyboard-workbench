# 交接单：任务 406（卡片 24，页面接入注册即主人）

## 执行规则

- 只做本交接单写的事。遇到这里没定的事，停下在对话里报告，不要猜。
- 不改 `checks.json`、本文件和 `.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新其他任务文件夹的 `check-result.json`，收尾前 `git checkout --` 还原，不提交。

## 目标

把注册页做进正式页面并接后台：登录页有「注册一个」入口；填名字密码注册即登录为主人、进入自己的首页；新主人首页为空并有「新建第一条」引导，新建后剪辑进轮播；重名/短密码有中文提示；手机宽度按原型独立版面。被邀请进的剪辑照旧出现在首页（现有列表渲染，不改）。原有登录/邀请流程不变。

## 依据

- 已验收原型 `.stride/19/prototype/`（注册页 register-form/rg-name/rg-1/rg-meter/rg-err、手机 m-register、空首页引导、登录页「注册一个」）。视觉与动效照它。
- 后台（任务 402 已合并）：`POST /api/auth/register` {name,password} → 200 {user:{name,role:'owner'}} + 会话 cookie；重名 400「这个名字已经有人用了」、短密码 400「密码至少 8 位」、空名字 400「请填显示名和密码」。
- 现有页面写法：`api.js` 的 `request`/`SBW`；`ui.js` 的 `setMode/toAuth/authenticate/openHome/enter`；`mauth.js` 用 prefixes ['','m-'] 绑定 login/setpw 提交与强度条；`index.html` 的 #auth/#m-auth 表单区；`home.js` 的空态 #empty。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `api.js`（加 SBW.register） |
| 修改 | `index.html`（登录页加注册入口；#auth/#m-auth 加注册表单） |
| 修改 | `ui.js`（setMode/toAuth/authenticate 支持 register；空首页引导） |
| 修改 | `mauth.js`（绑定注册提交与强度条，双前缀） |
| 修改 | `auth.css`、`m-auth.css`（注册表单样式，照原型） |
| 修改 | `home.js`（新主人空首页引导按钮 #empty-create / #m-empty-create） |
| 修改 | `DEVLOG.md`（最前面加中文记录） |
| 不动 | `.stride/toolbox/`、`.stride/24/checks.json`、本文件、edit.html 及分镜页脚本、后台 server/、原型 .stride/19/ |

## 步骤

1. **api.js**：`SBW.register = (name, password) => request('auth/register', 'POST', { name, password })`。
2. **index.html**：
   - 登录表单下加提示行＋按钮 `#to-register`「注册一个」（手机 `#m-to-register`），照原型。
   - #auth 内加 `<form id="register-form" hidden>`：`#rg-name`、`#rg-1`(password)、`#rg-meter`、`#rg-err`、提交按钮、返回登录 `#rg-back`；#m-auth 内加 `#m-register` 同构（`#m-rg-name/#m-rg-1/#m-rg-meter/#m-rg-err/#m-rg-back`）。样式照原型 auth.css/m-auth.css。
3. **ui.js**：
   - `setMode`/`toAuth` 增加 'register'：显示对应 register-form、隐藏 login/setpw；reset 与清错误列表加入 register 表单与 rg-err/m-rg-err、meter 复位。
   - `#to-register.onclick = () => setMode('register')`（手机同）；`#rg-back/#m-rg-back.onclick = () => setMode('login')`。
   - `authenticate(mode,…)`：mode==='register' 时 `await API.register(name,password)`，成功后 `user=result.user`，`await openHome(true)`（主人身份）。离线分支 register 走 F.setSession owner＋enter('owner')（保持离线演示可用）。
4. **mauth.js**：prefixes 循环里加 register 提交绑定（读 rg-name/rg-1，空名字提示「请填一个名字，意见上会标出是谁写的。」、短密码「密码至少 8 位。」，否则 submit('register',…)）与 rg-1 强度条（复用 setpw 的算法）。
5. **home.js**：主人且自己剪辑为空（列表无任何可见剪辑）时，空态显示引导文案＋按钮 `#empty-create`（手机 `#m-empty-create`）「新建第一条」，点击触发与 #new-edit 相同的新建对话框；有剪辑时不显示引导。受邀进的剪辑存在时不算空。
6. **DEVLOG** 按路径表更新。

## 限制

- 不改后台、不改分镜页、不改原型；登录/邀请/退出流程不变；不引入第三方包；不部署。
- 不提交口令、数据文件夹、视频、截图到 Git。
- 不改 `.stride/toolbox/`、`checks.json`、本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/24
```

两项（`check_page_register.py`，真实服务器＋无头 Edge，不需要样片/node）：
- `desktop`（标准 1461/1460）：登录页→注册一个→注册表单；短密码中文报错；注册成功进主人首页、空、有新建引导；经引导新建后轮播 1 条；重名中文报错；无脚本错误。
- `phone`（标准 1461 手机版面）：390 宽同流程，m-register/m-home/m-empty-create，版面按原型。

**回归**（仍须全过，看板编号）：`.stride/3`（roles 需样片+node）、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`（页面检查，需样片+node 的按其 README）。若不过停下报告，不要改检查。

## 收尾

勾选 1460、1461；add_note 中文结论（逐条验证所见）；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 406」）、push、开合并请求目标 main，不自己合并。