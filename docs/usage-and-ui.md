# Usage and interface: what was agreed

Result of the alignment interview on 2026-12-02, updated with the 2026-12-06 decision for task 396. Stage order lives in `ROADMAP.md`.

## How it is used

- Opened at three moments: before cutting (to align the storyboard), after a render (to review shot by shot), and when re-cutting after feedback. Not used as an always-on progress board.
- The user works mainly on a computer; the phone is an occasional viewing device.
- Two ways of using it. (1) As the agent's side panel: the agent keeps a callback open, so any note the user writes on a shot reaches it at once; it reads the note, makes the change itself, asks in conversation when something is unclear, and resubmits. The user can also skip the note box and just say it in conversation; both routes end the same way. (2) Opened as an ordinary web page by anyone invited.
- Review, not rendering: the page has a submit-for-review flow only. After the agent changes an edit it resubmits it; the user approves it or asks for changes, which sends it back to re-cutting. There is no render, no live preview and no render button; the user asks the agent in conversation to render.
- Notes: per-shot notes stay as they are. The copy-and-paste step is replaced by the callback above (side-panel use) and a "send notes" button (web-page use).
- Each note shows its handling state next to it: waiting, handled, or needs the user's answer.

## What each part is for

- Timeline: keep all five tracks (picture, cards, sound, cuts, subtitles). It is for viewing and locating only. Shot card times are read-only on the server page.
- Shot card, sound buttons, follow-scroll: keep as they are. The inside of an edit keeps its current dark look, and the priority there is that information reads clearly.
- Changed 2026-12-02 (user, on the prototype): the separate sound audition panel under the video is removed (the sound buttons on cards and timeline stay); on a shot card, notes show only a count of unread new notes, and opening them covers the whole page (same as on the phone); the video column and the shot-card column swap width by mouse position (mouse over the video side widens the video and narrows the cards; mouse over the cards side restores the current layout).
- Shot status marks (to-change, changed, approved) were first chosen, then taken out for now (user, 2026-12-02: "镜头状态先去掉"). Nothing else was chosen: no before/after comparison and no whole-video comment.

## Several edits

- A home view lists the edits before one is opened. Each entry shows a cover frame, duration and shot count, and current status (planning, re-cutting, approved).
- The home view is a 3D carousel like Aura Studio's account picker. There is no separate list below it. A keyword box on the home view narrows the carousel to the matching edits, and the user can keep sliding through those.
- Next to the carousel is a "view all" button that opens a page for finding an edit:
  - Search looks in the edit name and in the full subtitle and script text, so an edit can be found by a sentence the user remembers saying. Matches are highlighted.
  - Filters: date (created, last changed; today, this week, this month, a chosen range) and status. Nothing else was chosen. Archived edits are hidden by default and can be shown again (the agent's detail).
  - Two ways of laying the results out, with a switch: a wall of cover thumbnails (hovering a thumbnail cycles through a few frames of that edit so it can be recognised by picture) and a grouping by date (this week, last week, earlier). A text list and one-click shortcuts such as "waiting for my review" were offered and not chosen.
  - Search words and filters are kept when going back to the carousel, which then shows only the filtered edits.
- Every page change is a smooth transition with no hard cut: carousel to edit, home to view-all, tab switches, and cards appearing or disappearing after a search or filter.
- Opening an edit plays a sliding transition into it; once inside, the page is unchanged.
- New edits can be created both inside the page and through conversation with the agent.
- Housekeeping: rename, pin, archive finished edits (recoverable), and recent-first ordering.

## Changing shot timing

- Ask the agent to change a shot's start and end times. The agent reads the storyboard and saves the timing through MCP. Refresh the page to see the updated shot card and timeline. If the shot has changed since the agent read it, or the proposed time is outside the video or overlaps another shot, the server explains the rejection and keeps the existing timing.
- Manual timing edits and undo on the server page are deferred. The offline demo still has them. Moving, adding or removing shots, and changing cards, subtitles or sound points are outside this timing feature.
- Wide screens: everything that scrolls also responds to the mouse wheel and trackpad, with a smooth transition (user, 2026-12-02).
- Phone: a separately designed portrait layout, not the desktop page scaled down (user, 2026-12-02).

## Interface and devices

- Computer first. The phone can view an edit and write notes. Creating and archiving edits stay on the computer.
- Login screen: dark like the workbench, borrowing Aura Studio's motion. Aura Studio itself has no login screen, so the layout of the login page is open. After sign-in the login box shrinks into an avatar at the top right and the home content slides in with a spring bounce.
- Aura Studio's motion, for reference (`AuraStudio/.stride/380/v2/app.css` and `app.js`): chosen card flies into a top-left chip in about 0.7 s with overshoot; content then rises with a spring; moving between pages slides old content out to the left and new content in from the right.

## Sign-in and hosting

- Purpose: several people use one workbench hosted online.
- Roles: the owner can create, archive and review edits. Invited people can view, audition sounds and write notes. The agent changes shot times through MCP.
- Joining: the owner sends an invitation link and the invitee sets their own password. From 2026-12-08 anyone can register and become an owner with their own edit space; invitations carry a per-edit selection (D15–D16 below).
- Hosting and footage: decided, see D1 below.

## Decided before the split (2026-12-02)

The user's answers:

- D1 Hosting: an online server with footage and frames uploaded in full. For now it runs on the task-board (Stride) host; it moves to its own server later, so everything must move by copying the code and one data folder. Footage and images of people still never go into Git.
- D2 Notes are visible to everyone signed in, each marked with its writer.
- D3 Shot status (to-change, changed, approved) is taken out for now (user, 2026-12-02); the edit-level status and each note's handling state stay.
- D4 Phone: view, audition sounds, write notes. Creating, renaming, pinning and archiving are computer only. Shot times are read-only on both layouts.
- D5 "New edit" asks for a name only; the edit starts as 规划中, and the agent fills video and shots later through conversation and uploads them.
- D6 Updated 2026-12-06: the agent saves shot timing through MCP; manual timing changes and undo are deferred on the server page.
- D7 Long edits are deferred: not split until earlier work is done and a long edit exists.
- D8 Login and invite pages: their layout comes from the clickable prototype the user picks from.

Settled by the agent (technical):

- T1 Server: Python 3 standard library only (no packages), one process, SQLite for accounts, invites, sessions, notes, statuses and edit metadata; each edit's content (the current `window.EDIT` fields) is a JSON file next to its media in the data folder. The data folder path comes from an environment variable.
- T2 The server also serves the pages. Once a page is wired to the server it reads data from the server's API instead of `edits/index.js` and `edit.js`; local development runs the same server on localhost. Opening `index.html` from disk ends with that wiring.
- T3 The agent uses the backend API for uploads, notes and resubmission, and the MCP tools for querying storyboards and changing shot times. Both use the same agent token; see `server/README.md` for setup.
- T4 Side-panel use is the page opened with `?panel=1`: a note is sent as soon as it is saved. Otherwise notes stay drafts until the "send notes" button sends all of that edit's drafts.
- T5 Accounts: the owner account is created by a server command. Invite links are single-use and expire after 7 days; the invitee sets a display name and password; passwords are hashed with scrypt; sign-in is an HttpOnly cookie for 30 days. Roles: owner and invited (abilities as in "Sign-in and hosting").
- T6 Edit status: a new edit is 规划中; resubmitting sets 待审阅; the owner's approve sets 已通过, ask-for-changes sets 返工中. Only the owner approves or asks for changes.
- T7 The status and date fields of Stage 1 (`status`, `created`, `updated`) carry over as edit metadata on the server.

## Decided for accounts, settings and the installable app (2026-12-06)

The user's answers:

- D9 Registration: open to anyone with a name and password; a new account sees no edits until the owner grants access. Existing invited accounts keep full visibility. (Superseded by D15, 2026-12-08.)
- D10 Authorization granularity: per-edit checkboxes, plus a grant-all shortcut. Someone granted only some edits does not see edits added later; someone granted all does. (Superseded by D16, 2026-12-08.)
- D11 Settings page: self-service name and password change for everyone; owner-only user management (list users, remove users, revoke unused invites, authorize). Cache management comes with the offline feature. No appearance or motion settings.
- D12 The online site becomes an installable app on desktop and phone (manifest, service worker, icons). The offline prototype opened from disk stays as it is; it cannot be installed.
- D13 Offline scope: edits the signed-in user has watched (video, frames, shot data, notes) are cached on the device and can be reopened offline, read-only. Writing offline is out of scope; the page shows a needs-network hint.
- D14 Updates: silent. An installed app picks up a new deployment automatically on next open; no prompt.

Settled by the agent (technical):

- T8 Access model: `users` gains `access` (`all` | `listed`, default `all`) and `origin` (`invite` | `register`); a new `edit_grants(user_id, edit_id)` table holds per-edit grants. Registration creates role `invited`, `origin=register`, `access=listed`. Owner, existing invited rows and agent tokens keep full access. Grant-all sets `access=all`; revoking all sets `access=listed` and clears that user's grant rows. Every edit read path (list, single read, media, comments read/write) enforces visibility; ungranted access is 403 「没有权限查看这条剪辑」. `login`/`redeem`/`me` responses gain an `access` field.
- T9 Registration endpoint `POST /api/auth/register` is public like login; same validation and Chinese errors as invite redeem (name unique, password at least 8, scrypt hash, 30-day session cookie).
- T10 Removing a user deletes the account and its sessions and grants immediately; comments stay with the author name. Revoking an invite marks it unusable (410 「邀请链接已失效」); used invites are unaffected.
- T11 Name change re-checks uniqueness and updates the author name on the user's comments; password change verifies the old password, revokes other sessions and keeps the current one. Grants follow the account id.
- T12 App shell: web app manifest plus icons from the approved design (192/512 and apple-touch-icon); a service worker precaches pages, styles, scripts and sounds; silent update by immediate activation of a new worker; API responses are never cached (network only); offline opens the shell with an offline indicator.
- T13 Media cache: cache-on-view into a per-user cache namespace (video, frames, edit and notes snapshots); whole files stored, range requests synthesized from the cached file; LRU eviction under a storage cap, pinned edits exempt; caches are never served across accounts.
- T14 Cache management lives in settings: cached edits with sizes and cache time, pin, clear one, clear all, usage against the cap.
- T15 Entries: register link on the login page; settings and (when the browser offers install) install-app items in the avatar menu; iOS shows the share-then-add-to-home-screen hint.
- T16 Deployment reuses the existing server setup (same host, subdomain, auto-start); the move-by-copy instructions stay valid.

## Decided for the owner model (2026-12-08)

Supersedes D9–D10 and T8–T10. The user reviewed the prototype and corrected the model: a registrant is an owner, not a guest waiting for authorization.

The user's answers:

- D15 Registration makes an owner: anyone who registers gets their own edit space and the full owner abilities over their own edits (create, organize, review). They can also be invited into other people's edits. Owners never see each other's content unless invited.
- D16 Invitations are selected per edit: when generating an invite link the owner checks which of their own edits the invitee may see; the selection can be extended or revoked later. There is no grant-all shortcut and no global user list.
- D11 stands, with the owner zone renamed to "my invitees": an owner manages only the people they invited (visible edits, remove, revoke unused invites), plus their own account and cache.

Settled by the agent (technical):

- T17 Ownership: `edits.owner_id` binds each edit to its creating owner; existing edits belong to the original owner. Visibility = own edits + invitation grants (`edit_grants`). Registration creates role `owner`; invite-created accounts stay `invited`, scoped to the inviter. Agent tokens act for the deployment owner; existing tokens bind to the original owner.
- T18 Invites carry the selected edit ids; redeeming grants exactly those. The owner can change an invitee's grants later. Removing an invitee deletes the account and sessions; comments stay with the author name. Revoking an unused invite marks it unusable (410).
- T19 Self-service name/password (T11) and per-account cache isolation (T13) are unchanged by the model correction.
- T20 Existing check scripts that encode the old global-visibility model are updated by the advanced model inside each rework handoff; executors never edit them.

## Decided for members, levels and Agent callbacks (2026-12-08 evening)

Extends D15–D16. The user reviewed the prototype again and settled the member model.

The user's answers:

- D17 Settings manages members only: no invite-link management (links are single-use and expire on use). The invitee list shows name, ID and a "权限管理" button per row; the detail opens the per-edit access and levels.
- D18 Every edit gets a settings entry: member management from the edit side — list its members (people and Agents), kick any member, and set each human member's level for this edit.
- D19 Two levels per edit: 可查看 is pure read-only (no comments); 可审阅 adds writing comments and approve/ask-for-changes. Review rights are no longer owner-only.
- D20 Members can be Agents: an Agent member is added directly with a name, a callback URL and an edit selection; credentials are generated automatically. The callback fires only on new sent comments (including replies) on the Agent's edits. Each Agent's callback is isolated (its own URL and key, payload scoped to its own grants); delivery retries until it lands, so a running computer wakes the Agent.

Settled by the agent (technical):

- T21 `edit_grants` gains `level` ('view' | 'review'). Comment write/send requires review level (owner and Agent members excepted); the review endpoint accepts the owner or a review-level human member of that edit. New invitations default to view; levels are adjusted in member management. Existing invited accounts and existing selection grants migrate to review on their current edits (keeps their comment ability; the owner can demote).
- T22 Edit-side member endpoints: list members of my edit, kick (delete the grant), set a human member's level. The invitee-side list/detail carries the same grants.
- T23 Agent members live in their own table with a token, callback URL and secret; they authenticate with a Bearer token scoped to their grants, may write comments and mark handling states, never approve or ask for changes. The deployment owner's existing agent token is unchanged.
- T24 Callback delivery: on a sent comment, queue one delivery per Agent member granted on that edit; payload mirrors the wait items (edit, shot, writer, text, comment id), signed with the member's key; per-member cursor and retry with backoff until a 2xx; one member's failing endpoint never blocks another.

## Still open

- Long edits (D7).
