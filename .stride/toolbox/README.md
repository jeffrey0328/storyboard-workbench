# Project check scripts

| Script | What it checks | Tasks |
|--------|----------------|-------|
| `check_home.py <carousel\|search\|all\|transition>` | Edit home page in headless Edge on a throwaway copy with three fake edits (reuses the real sample edit's frames, needs `edits/ai-talk-sample`) | 382 |
| `check_server.py <upload\|read\|media\|portable>` | Backend on a throwaway data folder: upload the sample edit with `tools/sbw.py`, read it back, video range requests, path escapes, moving the data folder. Every request carries an agent token created on that folder (needs `edits/ai-talk-sample` and node) | 389, 384 |
| `check_auth.py <invite\|guard\|roles>` | Accounts on a throwaway data folder: owner command, login cookie (30 days), single-use 7-day invites, redeem, Chinese error messages, anonymous reads rejected, secrets stored hashed (`invite`, `guard`); role gate matrix for owner/invited/agent incl. pre-registered future routes, agent upload with a valid/wrong token (`roles`, needs `edits/ai-talk-sample` and node) | 384 |
