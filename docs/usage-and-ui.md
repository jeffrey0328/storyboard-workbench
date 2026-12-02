# Usage and interface: what was agreed

Result of the alignment interview on 2026-12-02 (five rounds of questions with the user). It records decisions only; nothing was built. Stage order lives in `ROADMAP.md`.

## How it is used

- Opened at three moments: before cutting (to align the storyboard), after a render (to review shot by shot), and when re-cutting after feedback. Not used as an always-on progress board.
- The user works mainly on a computer; the phone is an occasional viewing device.
- Two ways of using it. (1) As the agent's side panel: the agent keeps a callback open, so any note the user writes on a shot reaches it at once; it reads the note, makes the change itself, asks in conversation when something is unclear, and resubmits. The user can also skip the note box and just say it in conversation; both routes end the same way. (2) Opened as an ordinary web page by anyone invited.
- Review, not rendering: the page has a submit-for-review flow only. After the agent changes an edit it resubmits it; the user approves it or asks for changes, which sends it back to re-cutting. There is no render, no live preview and no render button; the user asks the agent in conversation to render.
- Notes: per-shot notes stay as they are. The copy-and-paste step is replaced by the callback above (side-panel use) and a "send notes" button (web-page use).
- Each note shows its handling state next to it: waiting, handled, or needs the user's answer.

## What each part is for

- Timeline: keep all five tracks (picture, cards, sound, cuts, subtitles). It is for viewing and locating only and cannot be edited (user, 2026-12-02); shots are edited on the shot cards.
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

## Editing inside the page

- Editable: shot start and end times only. Moving, adding and removing shots were taken out for now (user, 2026-12-02: the up, down, add-after and delete buttons were removed). Not chosen: card text, subtitles, sound-effect points.
- One way only (user, 2026-12-02): on the shot card, type start and end seconds. The timeline is not draggable.
- Changes save automatically. No version history was chosen; an undo button next to the shot list takes a wrong change back (agent's own detail, to be checked with the user at that stage).
- Wide screens: everything that scrolls also responds to the mouse wheel and trackpad, with a smooth transition (user, 2026-12-02).
- Phone: a separately designed portrait layout, not the desktop page scaled down (user, 2026-12-02).

## Interface and devices

- Computer first. On a phone it must be possible to view an edit and write notes; heavy actions (editing shots, creating or archiving edits) stay on the computer. This phone scope is the agent's reading of "computer first, phone occasionally" and is not yet confirmed.
- Login screen: dark like the workbench, borrowing Aura Studio's motion. Aura Studio itself has no login screen, so the layout of the login page is open. After sign-in the login box shrinks into an avatar at the top right and the home content slides in with a spring bounce.
- Aura Studio's motion, for reference (`AuraStudio/.stride/380/v2/app.css` and `app.js`): chosen card flies into a top-left chip in about 0.7 s with overshoot; content then rises with a spring; moving between pages slides old content out to the left and new content in from the right.

## Sign-in and hosting

- Purpose: several people use one workbench hosted online.
- Roles: the owner can create, edit shots and archive. Invited people can only view, audition sounds and write notes.
- Joining: the owner sends an invitation link and the invitee sets their own password.
- Hosting and footage: decided, see D1 below.

## Decided before the split (2026-12-02)

The user's answers:

- D1 Hosting: an online server with footage and frames uploaded in full. For now it runs on the task-board (Stride) host; it moves to its own server later, so everything must move by copying the code and one data folder. Footage and images of people still never go into Git.
- D2 Notes are visible to everyone signed in, each marked with its writer.
- D3 Shot status (to-change, changed, approved) is taken out for now (user, 2026-12-02); the edit-level status and each note's handling state stay.
- D4 Phone: view, audition sounds, write notes. Creating, renaming, pinning, archiving and editing shots are computer only (hidden on narrow screens).
- D5 "New edit" asks for a name only; the edit starts as 规划中, and the agent fills video and shots later through conversation and uploads them.
- D6 Wrong edits are recovered by undo only (within the open page); no version history.
- D7 Long edits are deferred: not split until earlier work is done and a long edit exists.
- D8 Login and invite pages: their layout comes from the clickable prototype the user picks from.

Settled by the agent (technical):

- T1 Server: Python 3 standard library only (no packages), one process, SQLite for accounts, invites, sessions, notes, statuses and edit metadata; each edit's content (the current `window.EDIT` fields) is a JSON file next to its media in the data folder. The data folder path comes from an environment variable.
- T2 The server also serves the pages. Once a page is wired to the server it reads data from the server's API instead of `edits/index.js` and `edit.js`; local development runs the same server on localhost. Opening `index.html` from disk ends with that wiring.
- T3 The agent talks to the server through one command-line script: upload an edit (data and media), wait for new notes (blocks, prints the notes and exits, so a background run wakes the agent), set a note's handling state with an optional question, mark a shot changed, resubmit an edit. It signs in with an agent token kept in a git-ignored local file.
- T4 Side-panel use is the page opened with `?panel=1`: a note is sent as soon as it is saved. Otherwise notes stay drafts until the "send notes" button sends all of that edit's drafts.
- T5 Accounts: the owner account is created by a server command. Invite links are single-use and expire after 7 days; the invitee sets a display name and password; passwords are hashed with scrypt; sign-in is an HttpOnly cookie for 30 days. Roles: owner and invited (abilities as in "Sign-in and hosting").
- T6 Edit status: a new edit is 规划中; resubmitting sets 待审阅; the owner's approve sets 已通过, ask-for-changes sets 返工中. Only the owner approves or asks for changes.
- T7 The status and date fields of Stage 1 (`status`, `created`, `updated`) carry over as edit metadata on the server.

## Still open

- Long edits (D7).
