# Edits

One folder per edit. Everything here except this file and `index.example.js` is git-ignored because it holds footage and frames.

```
edits/
  index.js              window.EDITS = [{ id, title }, ...]   (list shown in the dropdown)
  <id>/
    edit.js             sets window.EDIT (see below)
    final.mp4           the rendered video that plays in the page
    frames/<name>.jpg   one still per shot frame, named in edit.js
```

`window.EDIT` fields:

| Field | Meaning |
|-------|---------|
| `title` | Name shown in the dropdown and the tab |
| `video` | Video file in the edit folder |
| `D` | Video length in seconds |
| `SFX` | Map of sound id to label (`card`, `whoosh`, `tick`) |
| `shots` | `{ id, s, e, form, pip?, title, on, items?, sub, why, frames: [[file, time, caption]] }` |
| `cards` | `{ s, e, t }` text cards on the card track |
| `sfx` | `{ t, k }` sound points; `k` is a file name under `sfx/` |
| `cuts` | `{ t, d, l }` pause or removed-take markers |
| `subs` | `[start, end, text]` subtitle blocks |

Copy `index.example.js` to `index.js` and add an edit folder to start.
