# 交接单：任务 409（卡片 27，实现应用安装与静默更新）

## 执行规则

- 只做本交接单写的事。没定的事停下报告，不要猜。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新已跟踪的其他 `check-result.json`，收尾前 `git checkout --` 还原；未跟踪回归产物不提交。

## 目标

线上站点成为可安装应用：manifest＋图标＋service worker 齐全，电脑/手机浏览器出现安装入口（头像菜单「安装应用」，iOS 显示分享→添加到主屏幕引导）；服务器发新版后已安装应用下次打开自动用新版（静默）；断网时应用能打开外壳并显示离线提示，不白屏。离线剪辑回看不在本任务（#28）。从硬盘打开的离线原型不受影响。

## 依据

- 决策 T12（manifest/图标/SW  precache/静默更新/API 不缓存/离线外壳）。已验收原型 `.stride/19/prototype/` 的 install.js 与应用图标 SVG 作视觉与图标来源。
- 现有：`server/app.py` 静态白名单＋PAGE_TYPES；`ui.js`（!offline 分支）；`api.js` offline 判定。
- 检查 `check_pwa.py`：install（manifest/icons/sw/注册/安装入口）、offline（断网重载有外壳＋离线提示）。

## 路径

| 动作 | 路径 |
|------|------|
| 新增 | `manifest.webmanifest`、`sw.js`、`icons/icon-192.png`、`icons/icon-512.png`、`icons/apple-touch-icon.png` |
| 新增 | `tools/build_icons.py`（用无头 Edge 把原型图标 SVG 渲染成上述 PNG；提交脚本与产物） |
| 修改 | `server/app.py`（静态白名单＋MIME：manifest.webmanifest=application/manifest+json、sw.js=text/javascript 且带 Service-Worker-Allowed:/、icons/*.png=image/png、apple-touch-icon.png；sw.js 不缓存自身于 SW precache 之外） |
| 修改 | `index.html`、`edit.html`（link manifest、apple-touch-icon、theme-color；注册 SW 的脚本入口） |
| 修改 | `ui.js`（注册 SW；beforeinstallprompt 捕获→头像菜单 #mn-install/#m-mn-install；iOS 引导；离线提示条） |
| 修改 | `home.css`/`m-home.css`（安装入口与离线条样式） |
| 修改 | `DEVLOG.md` |
| 不动 | `.stride/toolbox/`、checks.json、本文件、原型、后台 API 行为、分镜页逻辑 |

## 步骤

1. **图标**：tools/build_icons.py 读原型图标 SVG（.stride/19/prototype/ 内的应用图标），用 Playwright 无头 Edge 渲染 192/512/180 PNG 到 icons/；运行并提交产物。
2. **manifest.webmanifest**：name/short_name=分镜工作台，start_url=/index.html，scope=/，display=standalone，background_color/theme_color 取定版深色，icons 192/512（type image/png）＋ apple-touch-icon  link 在 html。
3. **sw.js**：版本常量 CACHE='sbw-v1'；precache 外壳（/index.html、/edit.html、各 css/js、sfx、icons、manifest）；install→addAll＋skipWaiting；activate→清旧缓存＋clients.claim；fetch：navigation 请求 network-first 失败回缓存外壳；/api/ 与 /media/ 一律 network-only（不缓存）；其余静态 cache-first。
4. **server/app.py**：白名单加 manifest.webmanifest、sw.js、icons/、apple-touch-icon.png；PAGE_TYPES 加 .webmanifest/.png；sw.js 响应加 Service-Worker-Allowed:/ 头；确保 sw.js 与 manifest 不被登录门拦（公开静态）。
5. **html**：两页 head 加 manifest link、apple-touch-icon、theme-color。
6. **ui.js**：!offline 且 'serviceWorker' in navigator 时注册 /sw.js；捕获 beforeinstallprompt 存 deferredPrompt，显示 #mn-install/#m-mn-install（点击 prompt()）；iOS（/iphone|ipad/ 且非 standalone）菜单显示「分享→添加到主屏幕」引导项；navigator.onLine=false 或外壳 fetch 失败时显示离线提示条（文案含「离线」）。
7. **DEVLOG** 更新。

## 限制

- 不做离线剪辑回看/缓存管理（#28/#29）；不改后台 API 行为；离线原型（file://）不注册 SW、不受影响；不引入第三方包；不部署。
- 不提交口令/数据/视频/截图（icons 为自制图形，可提交）。
- 不改 `.stride/toolbox/`、checks.json、本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/27
```

两项（`check_pwa.py`，真实服务器＋无头 Edge）：
- `install`（1465）：manifest 200 且 standalone/start_url/192+512 图标、图标可取；sw.js 200 含 skipWaiting+clients.claim 且排除 api；页面注册 SW；合成 beforeinstallprompt 后头像菜单出现安装入口；无脚本错误。
- `offline`（1466 离线外壳部分）：先联网加载让 SW precache，断网重载仍渲染外壳且含「离线」提示，不白屏。
- 静默更新的「部署新版自动生效」与真机安装由 #30 部署任务实测；本任务以 skipWaiting+clients.claim＋版本常量保证机制。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`、`.stride/25`、`.stride/26`。需样片+node 的本机都有。不过停下报告，不要改检查。

## 收尾

勾选 1465、1466；add_note 中文结论；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 409」）、push、开合并请求 --base main，不自己合并。