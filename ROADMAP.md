# Roadmap

The workbench is built one stage at a time. A stage is done when its check passes in a real browser; the next stage starts only after that. What each stage should feel like is in `docs/usage-and-ui.md`.

| Stage | What it adds | Done when |
|-------|--------------|-----------|
| 0. Viewer (done) | One edit shown as a timeline plus horizontal shot cards with frames, subtitles, sound-effect buttons and a notes box; switch between several edits from a dropdown | Page loads from a local folder with no server; timeline, sound buttons and follow-scroll work |
| 1. Edit home and motion (done 2026-12-02) | A home view before an edit opens: a 3D carousel of edits (cover frame, duration, shot count, status) with a keyword box that narrows it, and a "view all" page with search over names and script text, date and status filters, a cover-thumbnail wall and a date-grouped layout; smooth transitions on every page change; the inside of an edit unchanged. Page only, no server | Typing a remembered sentence finds its edit; the carousel and view-all page agree on filters; every page change eases with no hard cut; opening an edit shows the same page as today |
| 2. Server, sign-in and roles | A small server behind the page: login screen (dark, with the fly-in motion after sign-in), invitation link with self-set password, owner and invited roles (owner edits, invited people view and write notes), a "send notes" button and the side-panel callback that deliver notes to the agent, per-note handling state, a submit-for-review flow (resubmit, approve, ask for changes), shot status marks, and library housekeeping in the page (new edit, rename, pin, archive) | An invited person signs in from a link, can view and send notes but not edit; a note written in the side panel reaches the agent at once and shows its handling state; resubmitting and approving change the edit's status; the owner can create, rename, pin and archive edits |
| 3. Edit shots in the page | Drag shot blocks and edges on the timeline, type start and end seconds on cards, reorder with buttons, add and remove shots; changes save automatically; undo | A change made in the page survives a reload and updates the edit's data; timeline and cards agree |
| 4. Long edits | Handle 10-minute edits with dozens of shots: search, jump list, lazy loading of frames | A 10-minute edit stays responsive |
| 5. Accounts and settings (decided 2026-12-06, owner model 2026-12-08) | Open registration where every registrant becomes an owner with a private edit space; invitations carry a per-edit selection; per-edit member levels (view read-only / review with comments and approve); edit-side member management with kick; Agent members with isolated wake-up callbacks on new comments; self-service name and password; settings page with account, cache and member management | A registrant lands in their own empty space and can create an edit; a view-level member cannot comment, a review-level member can comment and approve; kicking a member takes effect at once; a new comment wakes exactly the Agent members granted on that edit, each through its own signed callback |
| 6. Installable app and offline (decided 2026-12-06) | The online site installs to desktop and phone home screens with silent updates; watched edits (video, frames, shot data, notes) cache on the device for offline read-only viewing; cache management in settings | The installed app opens offline and plays a previously watched edit; a new deployment is picked up silently on next open; another account never sees the first account's cache; pinned edits survive automatic cleanup |

Dropped on 2026-12-02: live preview in the browser and the render bridge. Rendering stays in conversation with the agent.

## Open questions

Stages 2 and 3 were decided on 2026-12-02 (`docs/usage-and-ui.md` § Decided before the split). Stage 4 is deferred and not discussed yet. Stages 5 and 6 were decided on 2026-12-06 (`docs/usage-and-ui.md` § Decided for accounts, settings and the installable app); stage 3's deferred parts (drag, reorder, add/remove shots, shot status marks) stay deferred.

## Edit data

Each edit is a folder under `edits/` (see `edits/README.md`). Footage, frames and rendered videos are never committed to Git. Once the server exists they are uploaded to it in full.
