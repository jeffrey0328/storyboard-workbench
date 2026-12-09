# 交接单：任务 410（卡片 28，实现剪辑离线缓存与断网回看）· 高级档

## 执行规则

- 高级档：方案细节你可定，但须满足验收标准与决策 T13；遇到需要用户拍板的方向问题停下报告。
- 不改 `.stride/toolbox/`、`checks.json` 来让检查通过；检查不过最多修两轮，还不过停下报告。
- 回归若刷新已跟踪的其他 `check-result.json`，收尾前 `git checkout --` 还原；未跟踪回归产物不提交。

## 目标

登录看过/播放过的剪辑（视频、截图、镜头资料、意见）自动缓存到设备；断网时首页列出已缓存剪辑并带离线标记，点开能播放视频、看时间线与意见（只读），写操作提示需联网。缓存按账号隔离；超容量按最久未看自动清理，手动保留的不清理。

## 依据

- 决策 T13：cache-on-view、按用户命名空间、整文件存储＋Range 合成、LRU 上限＋保留豁免、离线只读＋需联网提示、跨账号不共享。
- 现有 `sw.js`（#27 已建外壳 precache、api/media network-only）——本任务把 media 与剪辑数据改为「联网时缓存、断网时回缓存」，并保持 api 的写操作不缓存。
- 现有 `ui.js`/`home.js`/`edit.js` 离线提示条（#27）。原型 `.stride/19/prototype/offline.js` 作离线首页/分镜视觉参考。
- 检查 `check_offline.py`：playback（看过→断网首页有缓存→打开能播/帧/时间线/意见可读/写提示需联网）、isolation（A 缓存 B 离线看不到）。

## 路径（可自定，但须覆盖）

- `sw.js`：media/剪辑数据/意见 的缓存策略（按用户命名空间 cache-on-view；Range 请求从整文件合成 206；断网回缓存）；LRU 上限与保留豁免；写操作（POST/PATCH/PUT）不缓存、断网时返回需联网错误。
- `ui.js`/`home.js`/`edit.js`/`medit.js`：离线首页列已缓存剪辑＋离线标记；离线分镜只读（隐藏写入口或写时提示需联网）；缓存管理数据接口（供 #29）。
- 样式：离线标记/只读提示照原型。
- `DEVLOG.md`。
- 不动：`.stride/toolbox/`、checks.json、本文件、原型、后台 API 行为。

## 验证

```
python <stride-toolbox>/scripts/run_checks.py .stride/28
```

- `playback`（1467）：看过样片→断网首页列缓存＋离线标记→打开视频能播、帧/时间线可见、写意见提示需联网；无脚本错误。
- `isolation`（1468 隔离部分）：A 缓存后，B（新注册）断网首页看不到 A 的缓存。
- LRU 上限与保留豁免（1468 清理部分）：检查未覆盖，你须自行实测（设小上限或塞满触发清理，验证最久未看被清、保留的不被清），并把所见写进结论。

**回归**（仍须全过，看板编号）：`.stride/3`、`.stride/11`、`.stride/12`、`.stride/13`、`.stride/14`、`.stride/24`、`.stride/25`、`.stride/26`、`.stride/27`。需样片+node 的本机都有。

## 收尾

勾选 1467、1468；add_note 中文结论（逐条验证所见，含 LRU/保留的自测所见）；add_output_directory（项目根目录，clear_first）；submit_task；agent_auto 落 awaiting_agent 就 approve_task。Git 任务分支提交（标题带「任务 410」）、push、开合并请求 --base main，不自己合并。不提交口令/数据/视频/截图。