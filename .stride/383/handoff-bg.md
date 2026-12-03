# 交接单：登录页背景还原，首页改用登录页原来的背景

执行档位：纯执行。你是新开的对话，看不到之前的任何聊天，只按本文件做。

## 规则

- 只改“路径”里列出的文件。不切分支、不推送、不动 Stride 任务台（任务台由调度对话写）。
- 某一步缺路径或缺选择，停下来在报告里说，不要猜。
- 单次写文件控制在 150 行以内。
- 画面只用示意色块，任何地方都不放真人图像。
- 最后用中文写一份简短报告：做了什么、验证输出、没做到的。

## 目标

背景要求被上一轮做反了。正确的是：

1. 登录页（含设密码页）的背景恢复成上一轮之前的原样，电脑和手机的三种版面都一样，登录页不能再被改。
2. 首页（电脑和手机）的背景改成登录页原来的那种：版面 1 的“中间亮、四周渐暗”柔和光晕（电脑登录页原来是 `radial-gradient(60% 50% at 50% 45%,#1d2433 0,var(--bg) 70%)`）。手机登录页版面 1 原来的背景以 50e553e 里的 m-auth.css 为准。
3. 这个光晕只在一处定义（例如 base.css 里一个变量或类），登录页版面 1 和首页都引用它，不各写一份。
4. 登录后登录框缩成头像、首页内容飞入时背景不换样，没有突然变化。

## 路径

都在 `D:\ProductDev\storyboard-workbench\.stride\383\prototype\`：`auth.css`、`m-auth.css`、`base.css`、`home.css`、`m-home.css`、`index.html`。检查脚本在上一级目录 `.stride\383\`（`check_ratio_bg.py` 里关于“登录页背景是平的”的断言要改成新的要求）。截图放 `.stride\383\evidence\`（沿用 `bg-*.png` 的名字，覆盖旧图）。

## 步骤

1. 看清上一轮改了什么：`git show b6fd0d0 -- .stride/383/prototype/auth.css .stride/383/prototype/m-auth.css .stride/383/prototype/base.css .stride/383/prototype/index.html`。其中凡是为了“让登录页背景变平”而做的改动（去掉版面 1 的光晕、版面 2 的左侧色块、版面 3 的封面墙及遮罩、把封面墙改成带框拼图等）都要还原；与背景无关的改动（例如画面比例）不要动。
2. 还原登录页：以 50e553e 为准，`git show 50e553e:.stride/383/prototype/auth.css`、`...m-auth.css`，再检查 `index.html` 里属于登录页背景的结构（封面墙等）是否也要还原。
3. 在 base.css 定义一处共用光晕（沿用 50e553e 里版面 1 的写法），让登录页版面 1 引用它。
4. 让电脑首页（`#home`）和手机首页（`#m-home`）的背景引用同一处光晕，不再是纯色。注意首页轮播的 3D 效果、卡片阴影和文字在新背景下仍清楚。
5. 改 `check_ratio_bg.py`：不再要求登录页边缘取色等于首页；改成断言（a）登录页版面 1 与首页用的是同一个光晕定义，（b）登录页三种版面的背景与 50e553e 一致。

## 验证（都要贴在报告里）

- `git diff 50e553e -- .stride/383/prototype/auth.css .stride/383/prototype/m-auth.css`：除了“引用共用光晕”的几行，不应有别的差异。把差异原文贴出来。
- 用无头 Edge（Playwright，参考 `.stride/383/` 里现有的 `check_*.py` 和 `_h.py`）依次打开：电脑登录页三种版面、设密码页三种版面、电脑首页、手机预览的登录页和首页；全程不能有页面报错（pageerror 为 0）。
- 截图存：`bg-login-1-desktop.png`、`bg-login-3-desktop.png`、`bg-home-desktop.png`、`bg-login-1-phone.png`、`bg-home-phone.png`（版面 3 要和上一轮之前一样是满屏封面墙，不是带框拼图）。
- 跑 `check_auth_home.py`、`check_ratio.py`、`check_ratio_bg.py`，全部通过。

## 收尾

做完后提交一次，提交信息以“任务 383：”开头，说明“登录页背景还原，首页改用登录页原来的光晕背景”。不推送。然后在报告里写上提交号。
