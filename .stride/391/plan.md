# 任务 391 交接单：按确认的原型还原新增界面

执行档位：纯执行。本单把集成决定全部定死；执行者只照做，不再做决定。遇到本单没有定死的事（路径、命名、行为取舍），停下，用中文在对话里报告，不猜、不绕。

## 执行规则

- 只做本单「步骤」里的事；只改「路径」表里列出的文件。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 下任何脚本。检查失败就修实现；认为检查本身错了，原样报告。
- 检查最多修两轮。两轮后仍失败，不提交，报告并交回主对话。
- 收尾前不 git commit、不改 `DEVLOG.md`（「收尾」一节说了才做）。

## 目标

把已验收的可点原型（任务 383）还原进真实页面 `index.html`（首页）与 `edit.html`（分镜页）：登录、设密码、头像与邀请链接、意见未读数与全屏意见页、提交审阅条、新建/改名/置顶/归档、镜头起止秒数与撤销，电脑和手机两套版面。只还原界面，点下去用假数据响应，不接后台；首页、搜索、分镜页原有功能不变。

## 依据（已定，不得更改）

- 外观与动效的权威：`.stride/383/prototype/`（用户 2026-12-03 验收通过）。还原时逐文件对照原型，色彩、圆角、间距、动效曲线以它为准。
- 容易漏掉的决定：`.stride/391/design-notes.md`（通用、登录、首页、分镜页、手机各节）。
- 用法与界面决定：`docs/usage-and-ui.md`（D1–D8、T2；2026-12-02 关于去掉音效试听面板、意见改未读数+全屏页、视频栏按鼠标位置调宽的三条）。
- 原有功能的行为基准：现有 `index.html`、`home.js`、`edit.html` 与 `.stride/toolbox/check_home.py` 的断言。
- 冲突裁决：原型与「原有功能不变」冲突时，保原有功能（查看全部页、名字+口播稿全文搜索、真实视频播放与跟随滚动）。其余一律以原型为准。

## 集成决定（定死）

1. **双页架构保留，不做单页应用。** `index.html` 承载：登录/设密码（电脑+手机）、首页轮播（电脑+手机）、查看全部页。`edit.html?edit=<id>` 承载：分镜页（电脑+手机）、全屏意见页。URL 契约不变；返回回到 `index.html`（不带参数）。页间跳转保留现有 `body.leave` 飞出 + 300ms 后跳转机制；首页↔查看全部保留现有 `.view`/`.off` 透明度渐变（`#home`、`#allv` 用 `.view`，不用原型的 `display:none` 切换，否则过渡动效回归检查会失败）。
2. **原型外壳保留。** 两页 body 结构都是：`#proto` 控制条 + `#frame > #phone > #statusbar + #app`，各屏 section 在 `#app` 内。控制条（宽度/身份/跳到/演示四组按钮）在假数据阶段保留，任务 392 接后台时一并去掉；控制条提示文案改为「只用假数据，不接后台；改动只存在这个浏览器里」。手机预览机制照原型：点「手机」在电脑浏览器显示固定 390×844 屏幕框、放不下等比缩小（`--k`）；真实窄窗口（`#app` 宽 <700px，ResizeObserver 判定）无外框直接铺满竖屏版面。
3. **登录门与假会话。** `localStorage['sb-session']` 存 `{role,name}`。index 无会话 → 显示登录页；账号密码任意非空即登录为 owner（名「主人（你）」）；设密码成功 → invited（显示名+「（受邀者）」）。登录表单按原型预填 owner/123456。edit.html 无会话 → `location.replace('index.html')`。控制条「登录页」「邀请链接打开后」：在 index 就地切换；在 edit 跳 `index.html?auth=login` / `?auth=setpw`，index 消费参数后用 `history.replaceState` 清掉。「退出登录」清会话回登录页。控制条「身份」切换直接改写会话 role 并触发 `rolechange`。
4. **假数据层 `fake.js`。** 三个 localStorage 键：`sb-meta`（`{id:{title,pinned,archived,status}}`，改名/置顶/归档/审阅状态的覆盖层）、`sb-new`（新建剪辑数组 `{id:'n'+Date.now(),title,hue,ratio:'16:9',created,updated}`，状态固定「规划中」，可被 sb-meta 覆盖）、`sb-session`（见上）。意见（含已发送、已读标记）、起止秒数改动、撤销栈只存内存，与原型一致，刷新即失。**不读不写旧的 `sb-note-*`；不改 `edits/` 下任何文件。** 演示意见种子照原型 `data.js` 的 `PROTO.notes`（镜头 2/3/5，含未读与「需要你回答」），对任何打开的剪辑按镜头 id 套用。
5. **真实内容替换原型占位。** 视频区用真实 `<video id="v">`（去掉 controls，`preload="metadata"`），宽度切换时在 `.vid` 与 `#m-pic` 之间移动同一个元素（播放进度不丢）；`#vplay`/`#m-vplay` 切换播放/暂停，`#vtime`/`#m-vtime` 显示 `currentTime / D 秒`。播放时钟用 `video.currentTime`，替换原型假时钟 `E.t`；`E.seek(t)` 即 `v.currentTime=t`。镜头卡片左图、全屏页头图、手机卡片左图用真实首帧截图（`background-image`），有真实图时隐藏原型的渐变与条纹装饰（`.pic::after`、`.mc-art`）；新建剪辑无截图，保留原型渐变占位。音效用 `sfx/*.wav` 真实文件（`Audio` 对象，沿用现有 `play(k)`），替换原型 `beep()` 合成音。
6. **画面比例。** 首页卡片比例由首帧图片 `naturalWidth/naturalHeight` 推出（gcd 约分显示如 `16:9`；分母 >20 显示 `x.x:1`；读取失败按 16:9）。分镜页 `--vr` 用视频 `loadedmetadata` 后的 `videoWidth/videoHeight`（回退 16:9），并写回 `E.edit.ratio` 供 `split.js` 用（竖屏剪辑不再变宽由此自动成立）。**不给 edits 数据文件加字段。**
7. **查看全部保留。** `#open-all` 按钮放首页顶栏、头像左侧（`.ghost` 样式）。`#allv` 的标记与逻辑（状态/日期筛选、两种摆法、高亮、悬停轮换画面、返回保留筛选）原样保留；`#chips` 小标签行保留在顶栏下方。手机宽度没有查看全部入口。归档的剪辑在轮播和查看全部里都隐藏，不做「显示已归档」开关。
8. **分镜页去掉的旧控件（均为用户已批准的设计变更）：** 顶部下拉切换剪辑（由返回首页取代）、视频下音效试听面板（`.lib`）、每镜 textarea 与「复制全部意见」按钮（由未读数+全屏意见页取代）。时间线提示用原型 `.tlhint` 文案。
9. **首页排序与文案。** 置顶优先、其余按 updated 降序。卡片副标题「N 镜 · M 分 S 秒 · 更新日期」（保留现有 `fmtDur` 措辞）；加载中「读取中」；0 镜「还没有镜头 · 日期」。桌面搜索保留现有全文搜索（名字+字幕口播稿，`loadOne` 机制不动）；手机 `#m-q` 按原型只搜名字。
10. **邀请链接是假文本** `https://workbench.example.com/invite/<12位随机字符>`，照原型；「模拟打开这个链接」就地切到设密码页。真实邀请 URL 是任务 392 的事，这里不做。
11. **登录/设密码各 3 种版面可切换**（`#lsw`、`.m-lsw` 保留）；登录框缩成右上角头像 + 首页内容弹性飞入照原型 `enter()`（含手机变体、减少动效直切）。
12. **ID/类名契约。** 原型所有 id 原样保留（检查脚本依赖）：auth、login-form、lg-user、lg-pass、lg-err、setpw-form、pw-name、pw-1、pw-2、pw-err、pw-meter、lsw、authcard、home、stage、empty、q、new-edit、cmenu、prev、next、count、avatar、av-ch、menu、mn-name、mn-role、mk-invite、logout、invite、inv-link、inv-copy、inv-open、inv-close、mask、dlg、dlg-t、dlg-in、dlg-x、toast、m-auth、m-login、m-setpw、m-lg-*、m-pw-*、m-home、m-avatar、m-chips、m-feed、m-none、m-q、m-menu、m-mn-name、m-mn-role、m-logout、m-menu-x、edit、back、ed-title、ed-status、follow、rbar、rb-ok、rb-no、rb-why、rb-send、rb-cancel、tlscroll、tlin、ruler、t-shots、t-cards、t-sfx、t-cuts、t-subs、shots、undo、saved、vplay、vtime、vid、m-edit、m-back、m-title、m-status、m-vid、m-pic、m-vplay、m-vtime、m-tlscroll、m-tlin、m-list、m-full、ms-close，以及类 cv/cur/gone/gear/own/pic/tags/tag/trow/shot/nbtn/ub/time/ro/cells/note/ns/reply/mc/mc-frame/mc-body/m-card/mblk/mmk/m-head/ms-body/mc-comp/mc-send/rbar.quiet。现有 id 保留：chips、open-all、allv、back-home、st-btns、date、d-from、d-to、lay-wall、lay-date、results、v。状态类统一用原型的 `.s-规划中/.s-待审阅/.s-返工中/.s-已通过`（现有 `s-plan` 等类名废弃，`statusTag` 随之改）。
13. **共用代码。** `drag.js` 的 `timelineDrag` 参数化为 `(sc, inner, {D, getT, onSeek})`，电脑手机共用，时间来自真实视频；`dragCarousel` 照搬。`wheel.js` 的 smooth 滚动只在分镜页加载（tlscroll 横、shots 纵）；首页轮播滚轮逻辑（原型 wheel.js 的 acc/lock 段）并入 `home.js`。`split.js` 照搬（鼠标位置调宽、140ms 延迟、减少动效直切）。
14. **`check_home.py` 已由高级档适配**（假登录态种子 + 新旧结构双选择器），全部行为断言未动，改造前后都须全过。执行者不得改它。
15. **暂缓不做：** 镜头状态标记（待改/已改/通过）、镜头上移/下移/删除/在后面新增、显示已归档开关、音效试听面板。
16. **版面契约：** 页面本身不滚动（body overflow:hidden），时间线与视频固定，只有 `#shots` 纵向滚动；手机是横向卡片滑动 + 全屏页内部滚动。电脑所有能滑的地方支持滚轮、顺滑过渡；系统「减少动效」时全部直切。
17. **只有图标的按钮**（返回、关闭、翻页、加号、设置、意见、播放、时间线试听点）不加外边框、不套圆圈方框，带 aria-label，照原型。

## 路径

| 动作 | 路径 | 说明 |
|------|------|------|
| 新建 | `base.css` | 原型 base.css 移植；并入 body.enter/leave 关键帧（两页共用） |
| 新建 | `auth.css`、`m-auth.css` | 原型同名文件移植 |
| 新建 | `home.css` | 原型 home.css 移植；吸收现有 index.html 内联样式中 chips/allv/tile/wall/grp/mark/.view 过渡等查看全部相关样式 |
| 新建 | `edit.css`、`m-edit.css` | 原型同名文件移植 |
| 新建 | `m-home.css` | 原型同名文件移植 |
| 新建 | `fake.js` | 决定 4 的假数据层 + 比例工具（原 data.js 的 ratioNum） |
| 新建 | `ui.js` | 原 app.js 移植：外壳/控制条/宽度与手机框/身份/show()/toast/ask/enter 动画/头像菜单与邀请；show() 按页面分支（index：auth/home/allv/m-auth/m-home；edit：edit/m-edit） |
| 重写 | `home.js` | 保留搜索/筛选/loadOne/chips/查看全部；轮播卡片、设置菜单、加号、滚轮换原型实现 |
| 新建 | `edit.js` | 原 edit.js + play.js 合并移植：真实数据装载、E 状态、边界/撤销、时间线渲染、审阅条、真实视频播放 tick |
| 新建 | `cards.js`、`notes.js`、`sheet.js` | 原型同名移植（真实截图、真实音效） |
| 新建 | `drag.js`、`wheel.js`、`split.js` | 原型同名移植（决定 13 的参数化） |
| 新建 | `mauth.js`、`mhome.js`、`medit.js` | 原型同名移植 |
| 重写 | `index.html` | head 改 link 七个 CSS 中本页所需（base/auth/home/m-auth/m-home）；body 按决定 1/2 重组；脚本顺序见步骤 4 |
| 重写 | `edit.html` | head link base/edit/m-edit；body 重组；保留现有数据装载脚本块（edits/index.js + document.write edit.js + 无剪辑提示） |
| 修改 | `DEVLOG.md` | 仅收尾时加一条 |

不改：`edits/`、`server/`、`tools/`、`sfx/`、`docs/`、`ROADMAP.md`、`AGENTS.md`、`.stride/383/`、`.stride/toolbox/`、`.stride/391/checks.json`、本文件。

## 步骤

1. 移植七个 CSS。先 base.css（ tokens、按钮、toast、dlg、`.own` 隐藏规则、控制条与手机框、enter/leave 关键帧），再 auth/home/edit/m-*。把现有 index.html 内联样式里查看全部相关部分移入 home.css；同名类（.btn/.ghost/.sub/.st/.search/.nav 等）以原型定义为准。`.cv` 尺寸、轮播 transform 参数照原型 home.css。
2. 写 `fake.js`：会话/覆盖层/新建剪辑的读写函数、演示意见种子、ratioNum 与首帧比例推断工具。
3. 写 `ui.js`：照原型 app.js，去掉原型专属的 `PROTO` 依赖改读 fake.js；show() 按决定 1 分支；enter() 动画照搬（clone 缩放到头像、home.pre/in 飞入、手机变体）；控制条「跳到」按决定 3 处理跨页。
4. 重写 `index.html`：外壳 + `#auth`（含 lsw）+ `#home`（.hd：h1、#open-all、avwrap；#chips；#stage；#empty；.tools：#q、#new-edit；#cmenu；.nav）+ `#allv`（现有 bar2/#results 原样）+ `#m-auth` + `#m-home` + `#mask/#dlg` + `#toast`。脚本顺序：`edits/index.js → fake.js → ui.js → drag.js → home.js → mauth.js → mhome.js`。
5. 重写 `home.js`：现有 list/loadOne/filtered/mark/snippet/renderAll/renderChips/refresh/showView 保留；buildCards/layout 换成原型 mkCard/renderHome（gear、tags、pic、右键菜单、cmenu 定位不超出窗口）；加号新建走 ask 对话框 + fake.js；openEdit 保留 body.leave + 300ms 跳转；排序按决定 9；封面用真实首帧（决定 5/6）。
6. 移植 `mauth.js`、`mhome.js`（手机首页轮播、chips、底部搜索、头像抽屉；无管理控件）。
7. 重写 `edit.html`：外壳 + `#edit`（.eh：#back、#ed-title、#ed-status、.follow；#rbar；.tl：tlgrid/labels/tlscroll/tlin 六轨；.tlhint；.em：.player>.vid>[video#v、#vplay、#vtime]，.listcol>.lhead[#undo、#saved]+#shots）+ `#m-edit`（m-top、m-vid、m-tl、m-car#m-list）+ `#toast`。数据装载脚本块保留。脚本顺序：`edits/index.js →（document.write 剪辑数据）→ fake.js → ui.js → edit.js → cards.js → notes.js → sheet.js → drag.js → wheel.js → split.js → medit.js`。
8. 写 `edit.js`：真实数据装进 E（shots 深拷贝、status 取 sb-meta 覆盖或 EDITS 行）；边界/撤销照原型（MIN 0.5、boundaryRange、snap/commit、Ctrl+Z）；时间线渲染照原型但音效按钮调真实 play(k)；审阅条照原型 play.js 的 renderStatus（状态写 sb-meta）；播放 tick 用真实视频 currentTime，跟随滚动条件照原型（follow 勾选且 播放中或电脑宽度）；控制条演示按钮（处理意见/重新提交）照原型。
9. 移植 `cards.js`（左图真实截图、起止输入、未读按钮）、`notes.js`、`sheet.js`（从卡片位置放大覆盖整页、关闭回同一张卡片、发送/回答、电脑手机共用）。
10. 移植 `drag.js`（参数化）、`wheel.js`、`split.js`。
11. 移植 `medit.js`：真实视频移入 #m-pic、timelineDrag 共用、横向卡片只浏览不动时间线、点卡片开全屏页。
12. 跑「验证」全部检查；失败修实现，最多两轮。

## 限制

- 纯 HTML/CSS/JS，无构建步骤，不引任何第三方库。
- 不接后台：不调 server/ 任何接口；假数据响应按决定 4。
- 暂缓项（决定 15）一个都不做。
- 素材、帧、真人图片不进 Git；不新建 edits/ 内容。
- 外观动效与原型的一致性由用户目视验收，不在脚本里假装能判；执行者不要为「看起来像」自创检查。

## 验证

```
python <stride-toolbox skill 根>/scripts/run_checks.py .stride/391
```

stride-toolbox skill 根即执行对话加载的 stride-toolbox skill 目录（插件缓存内，形如 `…/plugins/cache/local/stride/.desktop-revisions/<版本>/<id>/skills/stride-toolbox`）。共 12 项检查：check_home 四组（原有首页功能）+ check_ui 八组（load/auth/manage/review/shots/notes/phone/regress）。每条验收标准对应哪些检查见 `checks.json` 的 criteria 字段。检查只判客观部分（元素在位、可点、假数据响应、手机隐藏管理控件、原有功能回归、版面契约）；「版面和动效与确认的原型一致」由用户在任务页目视验收。

## 收尾

- 全部检查通过：`check_criterion` 勾选 passed_criteria；`add_note` 写中文结论（每条标准验证了什么、观察到什么，证明产品做到了什么；不写脚本名、命令、通过数）；`add_output_file` 登记 index.html、edit.html 与新建/重写的 css/js；`submit_task`（本任务 agent_human，提交后 awaiting_human）。
- 提交时在对话里给验收单：打开 index.html，走 登录→首页→新建/改名/置顶/归档→打开剪辑→起止秒数/撤销→意见全屏页→审阅条；控制条可切手机预览与受邀者身份。通过标准：外观动效与确认的原型一致、原有功能都在；说明没做的：暂缓项、未接后台（假数据）。
- 两轮后仍失败：不提交，中文报告做了什么、哪项失败、卡在哪。
- `DEVLOG.md` 加一条（改了什么/为何/涉及）；在当前分支 git commit，标题带「任务 391」，不 push，不开新对话。