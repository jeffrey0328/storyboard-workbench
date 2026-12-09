# 交接单：任务 411（卡片 29，页面接入离线缓存管理）

## 执行规则

- 只做本交接单写的事。没定的事停下报告，不要猜。
- 不改 `checks.json`、本文件、`.stride/toolbox/` 来让检查通过。
- 检查不过最多修两轮；还不过停下报告。
- 回归若刷新已跟踪的其他 `check-result.json`，收尾前 `git checkout --` 还原；未跟踪回归产物不提交。

## 目标

设置页加缓存管理区：列出已缓存剪辑（名字、占用空间、缓存时间），能标记保留、单个清理、全部清理，真实生效（清理后断网不再能打开该剪辑）；显示总占用与上限。电脑与手机两套版面照原型。

## 依据

- 决策 T14；原型 `.stride/19/prototype/settings.js` 缓存区（.crow 行、keep/clear 按钮、占用条）。
- #28 已暴露缓存管理数据接口（sw.js / ui.js 的缓存读写：列表、保留、单清、全清、占用/上限）。先读现有接口再绑。
- #25 设置页骨架（#settings/#m-settings、账号区）已在；缓存区加在账号区下。

## 路径

| 动作 | 路径 |
|------|------|
| 修改 | `index.html`（设置页加缓存区：#cache-list/#m-cache-list、#cache-used/#m-cache-used、#cache-cap/#m-cache-cap、#cache-clear-all/#m-cache-clear-all） |
| 修改 | `home.js`（缓存区渲染与 keep/clear/clear-all 绑定，调 #28 接口） |
| 修改 | `home.css`/`m-home.css`（缓存区样式照原型） |
| 修改 | `DEVLOG.md` |
| 不动 | 后台 server/、sw.js 缓存策略、分镜页、原型、`.stride/toolbox/`、checks.json、本文件、账号区/受邀者区行为 |

## 步骤

1. index.html 设置页账号区下加缓存区容器与按钮（id 如上）；行内 keep 按钮 `data-act="keep"`、clear `data-act="clear"`、行 `data-cache-id="<editid>"`。
2. home.js openSettings 时渲染缓存列表（名字/大小/时间/保留态），占用与上限读 #28 接口；keep 切换保留、clear 单清、clear-all 全清，均调 #28 接口后刷新列表与占用。
3. 样式照原型 settings.css 缓存区移植。
4. DEVLOG 更新。

## 限制

- 不改 sw.js 缓存策略/后台/分镜页/原型；不动账号区与受邀者区；不引入第三方包；不部署。
- 不提交口令/数据/视频/截图。
- 不改 `.stride/toolbox/`、checks.json、本文件。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/29
```

两项（`check_page_cache.py`，真实服务器＋无头 Edge，需样片+node）：
- `desktop`（1469）：看过样片→设置缓存区列该剪辑＋占用＋上限；keep 标「已保留」；单清后列表空且断网首页不再列该剪辑；重新缓存后全清空；无脚本错误。
- `phone`：390 宽同流程（m-cache-*）。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`、`.stride/25`、`.stride/26`、`.stride/27`、`.stride/28`。需样片+node 的本机都有。不过停下报告，不要改检查。

## 收尾

勾选 1469；add_note 中文结论；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 411」）、push、开合并请求 --base main，不自己合并。