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

- Timeline: keep all five tracks (picture, cards, sound, cuts, subtitles). The picture track is also where shots are edited later.
- Shot card, sound buttons, sound audition panel, follow-scroll, notes box: keep as they are. The user named nothing in the current page as annoying, so the inside of an edit keeps its current dark look, and the priority there is that information reads clearly.
- Add: a status mark on each shot (to-change, changed, approved). Nothing else was chosen: no before/after comparison and no whole-video comment.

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

- Editable: shot start and end times, shot order, adding and removing shots. Not chosen: card text, subtitles, sound-effect points.
- Two ways, kept in sync: drag shot blocks and their edges on the timeline's picture track (rough), and type start and end seconds on the shot card with up, down and delete buttons (exact).
- Changes save automatically. No version history was chosen; an undo is planned so a wrong drag can be taken back (agent's own detail, to be checked with the user at that stage).

## Interface and devices

- Computer first. On a phone it must be possible to view an edit and write notes; heavy actions (editing shots, creating or archiving edits) stay on the computer. This phone scope is the agent's reading of "computer first, phone occasionally" and is not yet confirmed.
- Login screen: dark like the workbench, borrowing Aura Studio's motion. Aura Studio itself has no login screen, so the layout of the login page is open. After sign-in the login box shrinks into an avatar at the top right and the home content slides in with a spring bounce.
- Aura Studio's motion, for reference (`AuraStudio/.stride/380/v2/app.css` and `app.js`): chosen card flies into a top-left chip in about 0.7 s with overshoot; content then rises with a spring; moving between pages slides old content out to the left and new content in from the right.

## Sign-in and hosting

- Purpose: several people use one workbench hosted online.
- Roles: the owner can create, edit shots and archive. Invited people can only view, audition sounds and write notes.
- Joining: the owner sends an invitation link and the invitee sets their own password.
- Not decided: which server it runs on, and whether videos and frames are uploaded in full, uploaded only as low-quality previews, or kept local. `AGENTS.md` currently keeps footage and any image of a person on the local machine, so this must be settled before anything goes online.

## Still open

- Where it is hosted, and where footage lives once it is online (above).
- Login page layout, and what the invite link's sign-up page looks like.
- Exact status words (an edit needs at least planning, waiting for review, re-cutting, approved) and who may change a shot's status.
- Settled by the agent at Stage 1: an edit's status and dates are fields (`status`, `created`, `updated`) in its entry in `edits/index.js`; until a server exists, whoever changes the edit updates them.
- How the side-panel callback is wired to the page's notes (technical, settled at the stage that builds it).
- Whether an invited person's notes are visible to other invited people.
- How the agent receives sent notes (technical, settled at the stage that builds it).
- Long edits (10 minutes, dozens of shots) were not discussed; kept last in the plan.
