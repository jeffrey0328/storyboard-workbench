# Edits

One folder per edit. Everything here except this file and `index.example.js` is git-ignored because it holds footage and frames.

```
edits/
  index.js              window.EDITS = [{ id, title, status, created, updated }, ...]   (list shown on the home page and in the dropdown)
  <id>/
    edit.js             sets window.EDIT (see below)
    final.mp4           the rendered video that plays in the page
    frames/<name>.jpg   one still per shot frame, named in edit.js
```

Entries in `index.js`: `status` is one of `规划中`, `待审阅`, `返工中`, `已通过`; `created` and `updated` are `YYYY-MM-DD` dates written by whoever edits the entry (the home page sorts by `updated` and filters by it). `status` and dates are optional; an entry without them shows no status and counts as "未记录日期".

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
