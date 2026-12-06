---
name: storyboard-workflow
description: Use when creating, filling, uploading, checking, submitting, or changing a Storyboard Workbench edit through the storyboard MCP tools.
---

# Storyboard Workbench

Use the `storyboard` MCP tools. Use the existing edit ID when the user wants to revise or resume an edit.

1. `create_storyboard({title})` creates an empty planning edit. Keep the returned `id` for the remaining calls. `list_storyboards({})` finds open edits; `get_storyboard({edit_id})` reads one in full.
2. `save_storyboard({edit_id, edit})` fills a planning edit or replaces a storyboard returned for changes, using the format below. The title matches the name returned by create. Saving data does not submit it or replace a storyboard already under review.
3. `upload_storyboard_media({edit_id, local_path, media_path})` streams one prepared file at a time. The source must be a nonempty regular file inside the current OpenCode location. Upload the video at `edit.video` and each frame at `frames/<frame name>.jpg`. Pass paths to the tool; do not read video bytes into the model or encode them into tool arguments. If an upload fails, retry with the same edit ID and media path.
4. `submit_storyboard({edit_id})` checks the data and media. If it names a missing file, upload that file and retry on the same edit. On success, report the `url` and `待审阅` status. Browser reviewers sign in with their own workbench account if prompted.
5. To adjust one shot, read the edit again. Pass `edit_id`, zero-based `shot_index`, `shot_id`, `expected_start`, `expected_end`, `start` and `end` to `update_shot_timing`. On conflict, read again before deciding whether to retry. Refresh the read-only browser page to see the saved times.

## Editable data

The required top-level keys are shown below. `D` is the video length in seconds; `ratio` is the width:height ratio. Shot IDs are unique positive integers, and shot intervals must fit within `D` without overlap. Every shot includes title and form, subtitles and intent (strings, empty if none), and a `frames` array. Frame rows are `[name without .jpg, second, caption]`; use `[]` when none are referenced. The other four tracks (`cards`, `subs`, `cuts`, `sfx`) also accept empty arrays; use `{}` for `SFX` when there are no sound labels. The available sound IDs are `card`, `tick` and `whoosh`.

```json
{
  "title": "Synthetic storyboard",
  "D": 3,
  "ratio": "16:9",
  "video": "demo.webm",
  "shots": [
    {
      "id": 1, "s": 0, "e": 1.4, "title": "Blue title card",
      "form": "Title card", "sub": "First scene", "why": "Introduce the demo.",
      "frames": [["opening", 0.5, "Opening frame"]]
    },
    {
      "id": 2, "s": 1.5, "e": 3, "title": "Gold title card",
      "form": "Title card", "sub": "Second scene", "why": "Show the transition.",
      "frames": []
    }
  ],
  "cards": [{"s": 0.3, "e": 1.2, "t": "Synthetic demonstration"}],
  "subs": [[0.2, 1.3, "First scene"], [1.6, 2.8, "Second scene"]],
  "cuts": [{"t": 1.4, "d": 0.1, "l": "Transition"}],
  "SFX": {"tick": "Light tap"},
  "sfx": [{"t": 1.7, "k": "tick"}]
}
```
