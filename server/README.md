# Storyboard workbench backend

A resident server using only the Python 3 standard library. All edits, storyboard data and media live inside one data folder, so moving the server means copying that folder.

## Start

    python server/app.py --data DIR --host 127.0.0.1 --port 8790

Without `--data` the folder comes from the `SBW_DATA_DIR` environment variable.

Create the owner for the same data folder as described below, then open
`http://127.0.0.1:8790/` in a browser. Sign in with that owner's name and password.
Use the desktop account menu to generate a single-use invite for a guest. To view a
local edit through the server, upload it with `tools/sbw.py` using an agent token.
The server pages show the server's edits and never load edits or demo accounts from
the browser's local files. Opening `index.html` from disk still runs the offline
demo. The server's storyboard page supports playback, seeking, comments and edit
review. Shot times are read-only on the page; an agent can change them through MCP.

## Data folder

`sbw.db` (SQLite index of edits), `edits/<id>/edit.json` (one edit's storyboard), `edits/<id>/media/...` (video and frames uploaded by `python tools/sbw.py --server URL push edits/<id>`).

## Migrate

The live copy is the program directory plus one data folder. Stop the service, copy both, start again, then point the reverse proxy at the new process.

Typical layout on a Linux host:

- program: `/opt/storyboard/current` (this repo's `server/`, pages, `sfx/`, `tools/`)
- data: `/var/lib/storyboard` (`sbw.db`, `edits/<id>/…`)
- process: systemd unit `storyboard.service`, listening on `127.0.0.1:8790`
- public name: Nginx `server_name` plus the certificate for that name

To move:

1. Stop `storyboard.service`.
2. Copy the program directory and the whole data folder. Permissions stay with the service account.
3. Install the unit and Nginx site on the new machine, changing only the domain and certificate paths.
4. Start the service and reload Nginx. Accounts, edits, comments and videos come across with the data folder.

A second copy on the same machine is the same steps with another data directory, port and `server_name`.

## Accounts

Create the owner once on the server (the password is read from stdin, at least 8 characters; only one owner is allowed):

    python server/app.py --data DIR create-owner --name NAME

Create an agent token (the token is printed once to stdout; only its hash is stored, several tokens are allowed):

    python server/app.py --data DIR create-agent-token --name NAME

`tools/sbw.py` and `tools/sbw_mcp.py` send the token as `Authorization: Bearer ...`. Token sources, in priority order: the `SBW_TOKEN` environment variable, the file named by `SBW_TOKEN_FILE`, then `tools/sbw-token.txt` (git-ignored).

## Auth and roles

- Login is `POST /api/auth/login` with name and password; the session is an HttpOnly `sbw_session` cookie valid for 30 days. `POST /api/auth/logout` ends it. Passwords are stored as scrypt hashes.
- An owner creates one-time invite links with `POST /api/invites` (valid 7 days). A guest redeems `POST /api/invites/<token>/redeem` with a display name and a password (at least 8 characters), is signed in automatically, and sees that owner's edits.
- Anyone can also register without an invite: `POST /api/auth/register` with a display name and a password (at least 8 characters) creates an owner account and signs it in at once; a duplicate name, a short password or a blank name is refused with a Chinese reason.
- The owner and invited users change their own display name with `PATCH /api/auth/me` `{"name": "..."}`; a blank or duplicate name (including the owner's) is refused with a Chinese reason, and past comments show the new author name while per-edit grants stay tied to the account id.
- `POST /api/auth/password` with `old_password` and `new_password` (at least 8 characters) changes one's own password; a wrong old password or a short new password is refused with a Chinese reason, and success revokes the sessions on the other devices while the current one stays signed in. Agents get 403 on both.
- Every account is an owner: registering makes one at once. Each edit belongs to one owner (`edits.owner_id`). An owner lists and reads only their own edits; an invited user sees the edits of the owner who invited them (`users.inviter_id`); an agent token acts for the owner it was created for (`agent_tokens.owner_id`). Per-edit grants in `edit_grants` add single edits on top. Reading another owner's edit or media gets 403 没有权限查看这条剪辑; renaming, restoring, submitting, reviewing, changing shots or uploading into it gets 403 没有权限操作这条剪辑. Edits and invited accounts that predate this rule belong to the first owner account.
- An invite can carry a selection: `POST /api/invites` with `{"edits": ["edit-…", …]}` only accepts the caller's own existing edits and makes the guest an account that sees just those edits (list, media and comments); an invite without `edits` keeps the old meaning, the guest sees all of the inviter's edits, and edits created later never spread to a guest who was picked by selection. A grant made this way starts at level `view` (read-only); the owner raises it to `review` in member management.
- `PATCH /api/invitees/<user_id>` (owner only) replaces the selection for one of the caller's own invitees at once: `{"edits": [...]}` extends or narrows it, an empty list revokes everything. An unknown invitee or another owner's invitee gets 404 找不到这个受邀者; an edit that is not the caller's gets 400 只能勾选自己的剪辑.
- `GET /api/invitees` (owner only) lists the caller's own invitees with name, creation time, access mode and the edits each one can see; `DELETE /api/invitees/<user_id>` (owner only) removes one of them, which ends their sessions and blocks further sign-in while past comments keep the author name. An unknown invitee or another owner's invitee gets 404 找不到这个受邀者.
- `POST /api/invites/<token>/revoke` (owner only) voids one of the caller's own unused invite links: opening it answers 410 邀请链接已失效 and no account can be created from it, while a used invite is refused with 400 邀请链接已被使用 and a second revoke is a harmless 200. An unknown or another owner's invite gets 404 找不到这条邀请.
- The two page entry points and their listed styles, scripts, and sound effects are public. Edit data and media still need a session cookie or an agent token; anonymous requests get 401, wrong roles get 403.
- Roles: owner — manage edits, invites, comments and review; invited — read edits and media, and write comments or review on an edit only at review level (a view-level member is read-only); agent — upload edit data and media, update shot times, read and mark comments, restore and submit edits.
- Agent members are added by the owner with `POST /api/agents` `{"name", "callback_url", "edits": [...]}`: a Bearer token and a signing secret are generated at once and returned only there; the member sees only the picked edits, may write comments and mark handling states, and never reviews or submits. `GET /api/agents`, `PATCH /api/agents/<id>` and `DELETE /api/agents/<id>` manage them (owner only; another owner's agent gets 404), and deleting a member revokes its token at once.
- A sent comment on an edit queues one wake-up callback per Agent member granted on that edit: a background thread POSTs the payload (edit, shot, author, text, comment id) to that member's own URL, signed with `X-SBW-Signature` (HMAC-SHA256 with the member's secret) and labelled `X-SBW-Member-Id`; delivery retries with backoff until a 2xx, and one member's failing endpoint never blocks or duplicates another.

## Edit management

On the desktop home page, the owner can create an empty planning edit and open
its storyboard immediately. The card settings and context menu support renaming,
pinning, unpinning and archiving. The carousel and the full list follow server
order and omit archived edits. These controls are hidden for guests and on phone
layouts.

After the agent submits or resubmits an edit, any open storyboard page picks up
the review status within its three-second refresh cycle. The desktop owner can
approve the edit or confirm a request for changes. Put revision instructions in
shot comments. Invited users and phone layouts show the status only. The home
carousel and the full list show the server's latest status and modification date.

- `POST /api/edits` (owner, agent) with `{"title": "..."}` creates an empty edit: server-generated id `edit-<8 hex>`, status `规划中`, created and updated today, no `edit.json` yet. A blank title gets 400.
- `PATCH /api/edits/<id>` (owner only) accepts `title`, `pinned`, `archived` (the last two must be JSON booleans); nothing recognizable gets 400. Renaming also updates `edit.json` when it exists. Pinning alone does not touch `updated`; renaming or archiving sets it to today. Archiving deletes no files, media or comments.
- `POST /api/edits/<id>/restore` (owner, agent) un-archives the edit and bumps `updated`; already-unarchived is a harmless 200.
- `POST /api/edits/<id>/submit` (owner, agent) sets the status to `待审阅` and bumps `updated` to today from any current status; the request body is ignored and no content file is written. A missing `edit.json` gets 400 `这条剪辑还没有内容` with nothing changed. Response body equals `GET /api/edits/<id>`.
- `POST /api/edits/<id>/review` (owner, or an invited member with review rights on that edit) answers the latest submit with `{"action": "approve"}` → `已通过` or `{"action": "changes"}` → `返工中`, bumping `updated` to today; no content file is written. A missing/other/non-string action gets 400 `参数不合法`; a status that is not `待审阅` gets 400 `这条剪辑不是待审阅状态`; a caller without review rights on the edit gets 403 `没有权限操作这条剪辑`. Response body equals `GET /api/edits/<id>`.
- Human members of an edit have two levels: `view` is read-only; `review` adds writing comments and approving/asking for changes. Existing grants and legacy full-access invited accounts keep review ability; the owner manages them per edit: `GET /api/edits/<id>/members` lists the owner (`kind: "owner"`) and human members (`kind: "human"`, with `level`) by account creation time; `PATCH /api/edits/<id>/members/<user_id>` `{"level": "view"|"review"}` changes one level (an invalid level gets 400 `参数不合法`, a non-member gets 404 `找不到这个成员`); `DELETE /api/edits/<id>/members/<user_id>` kicks a member, which takes effect at once (kicking the owner gets 400 `不能移除主人`). Owner only; managing another owner's edit gets 403 `没有权限操作这条剪辑`.
- `PUT /api/edits/<id>/shots/<n>` (owner, agent) changes shot `n` (0-based array index) using `{"s": <num>, "e": <num>}`. Agent requests must include `X-SBW-Expected-Shot` containing URL-encoded JSON `[shot_id, expected_start, expected_end]`; the header is optional for existing owner callers. If the shot no longer matches, the server returns 409 and asks the caller to read the storyboard again. Invalid times, missing video length, and overlapping shots are rejected with a Chinese reason. Touching another shot's boundary or ending at the video length is allowed. A rejection leaves the content and date intact. Success changes only the shot's `s` and `e` and updates the modification date; the response is the full edit detail.
- `GET /api/edits` lists only unarchived edits, pinned first, then most recently updated first; entries carry `pinned`. There is no show-archived query switch. `GET /api/edits/<id>` adds the `pinned` and `archived` booleans and still serves archived edits.
- Commands: `python tools/sbw.py new --title NAME` creates an edit and prints only the new id; `python tools/sbw.py restore <id>` brings an archived edit back; `python tools/sbw.py submit <id>` resubmits an edit for review (status `待审阅`).

## Agent storyboard workflow through MCP

`tools/sbw_mcp.py` uses [MCP stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports#stdio)
and opens no listening port. It calls the backend at `SBW_SERVER` with the
existing agent credential. It exposes seven tools:

| Tool | Result |
| --- | --- |
| `create_storyboard(title)` | Creates a planning edit with a server-generated ID. |
| `list_storyboards()` | Lists unarchived edits. |
| `get_storyboard(edit_id)` | Reads the full edit, including the current shots. |
| `save_storyboard(edit_id, edit)` | Fills or replaces the full storyboard for a planning or returned edit. The title matches the existing name and the save does not alter the review state. |
| `upload_storyboard_media(edit_id, local_path, media_path)` | Streams one prepared video or image from inside the current workspace to a path within the edit. Retry using the same edit and media path. |
| `submit_storyboard(edit_id)` | Checks the full data and every referenced file, moves the edit to `待审阅`, and returns `url`. If something is missing it names the missing data or file and keeps the draft. |
| `update_shot_timing(...)` | Updates one shot after checking its current ID and times. |

The checked saves and submissions use the existing data and submit routes with
`X-SBW-Storyboard-Workflow: 1`. The existing CLI and browser flows still use
their previous contracts; use the updated backend with the packaged plugin.
The review URL opens the edit directly. If sign-in is needed, only the edit ID
is carried through sign-in and the browser returns to that edit on the same site.

### OpenCode V2 plugin

```sh
python tools/build_opencode_plugin.py
```

The ZIP is written to `.stride/396/outputs/opencode-storyboard-workbench.zip`.
See [install and uninstall](../plugins/opencode/README.md) for the project-only
setup and [storyboard data guidance](../plugins/opencode/skills/storyboard-workflow/SKILL.md)
for a complete example. The package includes the runtime and this guidance; it
does not contain a token or test media.

For a local proof with generated title cards and no footage of people, create
the separate media fixture:

```sh
python .stride/toolbox/check_storyboard_workflow.py --fixture .stride/396/outputs/synthetic-proof
```

Copy that folder into the location used by the Agent. Create the edit using the
title in `storyboard.json`, save that JSON as `edit`, upload `demo.webm` and
`frames/opening.jpg` to the corresponding relative paths, then submit. This
fixture generator uses Playwright and Microsoft Edge.

### Direct MCP configuration

For clients that do not load the plugin, the following is the direct
[OpenCode V2](https://opencode.ai/docs/mcp-servers) configuration from the
repository root. Set `SBW_SERVER` and the credential in OpenCode's environment,
or use a token file.

```json
{
  "mcp": {
    "servers": {
      "storyboard": {
        "type": "local",
        "protocol": "legacy",
        "command": ["python", "tools/sbw_mcp.py"],
        "environment": {
          "SBW_SERVER": "{env:SBW_SERVER}",
          "SBW_TOKEN": "{env:SBW_TOKEN}"
        }
      }
    }
  }
}
```

To change timing, find the shot under `edit.shots`. Pass the zero-based
`shot_index`, the positive integer `shot_id`, `edit_id`, the previous times
as `expected_start` and `expected_end`, and the new `start` and `end`. On a
conflict, read the current edit again. Refresh the browser to see the saved
times. The browser's manual timing controls remain available in the offline demo
only.

## Comments

Owners and review-level invited members leave per-shot notes on an edit (view-level invited members are read-only); the agent reads and marks them.

Open a shot card on `edit.html?edit=<id>` to write a private autosaved draft.
Clear the text to remove the draft, or choose “发送意见” to send all your drafts for
that edit to the agent. Open `edit.html?edit=<id>&panel=1` for the sidebar flow:
“保存并发送” or Enter sends just the current shot's text. Sent comments show the
author, handling status and any agent question. The page checks for updates every
three seconds. To answer a question, write and send a new comment.

- `POST /api/edits/<id>/comments` with `{"shot", "text", "send"}` upserts the caller's single draft per shot (`send: true` saves and sends at once — the sidebar flow). Saving blank text deletes the draft. Agents cannot write.
- `POST /api/edits/<id>/comments/send` sends all of the caller's drafts on that edit at once (the web flow's "send comments" button).
- `GET /api/edits/<id>/comments` returns every sent comment (visible to all signed-in roles, with the author's name) plus the caller's own drafts.
- `PATCH /api/edits/<id>/comments/<cid>` (agent only) sets the handling status — `待处理` / `已处理` / `需要你回答`, optionally with a one-line `question` kept only on `需要你回答`. Drafts cannot be marked.
- `GET /api/comments/wait?timeout=<sec>` (agent only, default 25, clamped to 1–60) blocks until comments newer than that token's server-side cursor arrive, then returns them and advances the cursor — a delivered comment never wakes the agent twice, and comments sent while nobody waits are delivered on the next call. `python tools/sbw.py wait [--timeout N]` wraps it: it prints one line per new comment and exits, or prints `没有新意见` after `--timeout` seconds of nothing.
