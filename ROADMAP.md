# Roadmap

The workbench is built one stage at a time. A stage is done when its check passes in a real browser; the next stage starts only after that.

| Stage | What it adds | Done when |
|-------|--------------|-----------|
| 0. Viewer (done) | One edit shown as a timeline plus horizontal shot cards with frames, subtitles, sound-effect buttons and a notes box; switch between several edits from a dropdown | Page loads from a local folder with no server; timeline, sound buttons and follow-scroll work |
| 1. Edit library | A home view listing every edit (cover frame, duration, status); create an empty edit entry; open an edit from the list | A new edit can be added without touching code and appears in the list |
| 2. Editable storyboard | Change card text, card timing, sound-effect points, shot titles and notes in the page, and save them back to the edit's data | A change made in the page survives a reload and is written to the edit's data file |
| 3. Live preview | Cards, subtitles, picture-in-picture and sound effects drawn over the base video in the browser, so a change is visible at once without rendering | Preview and rendered output agree on timing for the same edit |
| 4. Render bridge | A small local service that turns an edit's data into a rendered video with the existing ffmpeg pipeline, with progress and a result link | One button renders an edit and the result opens in the page |
| 5. Accounts | Sign-in so edits and footage belong to a user | Open questions below are answered first |
| 6. Long edits | Handle 10-minute edits with dozens of shots: search, jump list, lazy loading of frames | A 10-minute edit stays responsive |

## Open questions (decide before the stage that needs them)

- Stage 5: what is sign-in for — several people sharing one hosted workbench, or protecting personal footage on one machine? Where is it hosted?
- Stage 2: save through the browser's file access, or through the Stage 4 local service? This decides whether Stage 2 or Stage 4 ships first.
- Stage 3: which effects must match the final render exactly (card animation, picture-in-picture shrink, subtitles)?

## Edit data

Each edit is a folder under `edits/` (see `edits/README.md`). Footage, frames and rendered videos stay local and are never committed.
