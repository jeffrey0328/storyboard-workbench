# Storyboard Workbench

A static web page for reviewing and planning a talking-head video edit: timeline on top, one horizontal card per shot, sound-effect buttons, a notes box per shot. No build step; open `index.html` from disk.

## Rules

- Footage, frames and rendered videos live under `edits/` and are git-ignored; never commit them or any image of a person.
- Keep the page dependency-free (plain HTML, CSS, JavaScript). New stages are in `ROADMAP.md`; build them one at a time and update `DEVLOG.md` when a stage changes.
- Layout contract: the page itself does not scroll; the timeline and video stay fixed and only the shot list scrolls. The follow-scroll moves the list only when the current shot is not fully visible.
- Verify UI changes in a real browser (headless Edge through Playwright) for load errors, the timeline, sound buttons and follow-scroll before reporting done.
- The sound files in `sfx/` are generated originals; no third-party audio.
