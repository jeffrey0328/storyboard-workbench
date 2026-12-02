# Project check scripts

| Script | What it checks | Tasks |
|--------|----------------|-------|
| `check_home.py <carousel\|search\|all\|transition>` | Edit home page in headless Edge on a throwaway copy with three fake edits (reuses the real sample edit's frames, needs `edits/ai-talk-sample`) | 382 |
| `check_server.py <upload\|read\|media\|portable>` | Backend on a throwaway data folder: upload the sample edit with `tools/sbw.py`, read it back, video range requests, path escapes, moving the data folder (needs `edits/ai-talk-sample` and node) | 389 |
