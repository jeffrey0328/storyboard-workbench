# Storyboard Workbench

A static web page for reviewing and planning a talking-head video edit: timeline on top, one horizontal card per shot, sound-effect buttons, a notes box per shot. No build step; open `index.html` from disk.

## Rules

- Footage, frames and rendered videos live under `edits/` and are git-ignored; never commit them or any image of a person.
- Keep the page dependency-free (plain HTML, CSS, JavaScript). New stages are in `ROADMAP.md`; build them one at a time and update `DEVLOG.md` when a stage changes.
- Layout contract: the page itself does not scroll; the timeline and video stay fixed and only the shot list scrolls. The follow-scroll moves the list only when the current shot is not fully visible.
- Verify UI changes in a real browser (headless Edge through Playwright) for load errors, the timeline, sound buttons and follow-scroll before reporting done.
- The sound files in `sfx/` are generated originals; no third-party audio.
- `index.html` is the edit home (carousel, search, view-all, scripted by `home.js`); `edit.html` is the per-edit storyboard page, to which the layout contract above applies.
- `.stride/` is tracked in Git (task notes, evidence, task records); footage and images of people stay out of it.

<!-- stride:auto-process -->
Development of this project is managed with Stride. Prefer the Stride MCP (plugin) for project/task progress, registering/replacing outputs, conclusions, and criterion media; CLI is optional/legacy for local `.stride` helpers. Each task has a folder `.stride/<board number>/` — the number shown on the project card; when numbers shift, sync renames the folders and rewrites stored path references. Put that task's notes, evidence, and other task files in its own folder. In conversation refer to a task by its board number and title (#N 任务名); the internal id is only for tool calls.

Record each deliverable via MCP `add_output_file` / `add_output_directory` (or legacy `task output add`). Keep only the current latest outputs: `clear_outputs` then add replacements — do not leave superseded outputs. Acceptance evidence (结论 / criterion media) may accumulate. Load `stride-workbench` from the Stride plugin and follow it: webpage/text/image/video use 查看 on the task page — do not paste filesystem paths as the primary deliverable in chat; installers/zips/packages may use path / 打开路径.

Write acceptance evidence as the conclusion only. Do not put the process in the task detail. The user asks about the process in the conversation. The description, criteria and conclusion carry concrete plain-language results the user can read without knowing the code or the scripts: what the task makes, what each criterion verifies, what was observed; a test/build/scan pass is written as what it proves about the product, not as a command name plus pass counts.

Attach `/stride-workbench` once on the first turn of a conversation. Later turns in that same conversation use the attached skill and do not attach it again.

A user-visible reply ends with exactly one Markdown open link (not a pair), never both a project link and a task link. Labels are Chinese. No 电脑/手机 dual labels.

A message about the project, or about general project progress, includes only:

[打开项目](https://stride.jeffrey-hub-private.com/projects/<project id>)

Desktop and phone share the same authenticated public HTTPS origin. Do not put the password in a link or message.

A message about a task, including submission, `awaiting_human`, and an acceptance reminder, includes only the task link. Do not also append the project link:

[打开任务](https://stride.jeffrey-hub-private.com/projects/<project id>?task=<board number>)

To work through this project's ready tasks one at a time, send `@stride-workbench 推进当前项目` in this conversation.
<!-- /stride:auto-process -->
