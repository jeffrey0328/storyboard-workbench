# Storyboard workbench backend

A resident server using only the Python 3 standard library. All edits, storyboard data and media live inside one data folder, so moving the server means copying that folder.

## Start

    python server/app.py --data D:\sbw-data --host 127.0.0.1 --port 8790

Without `--data` the folder comes from the `SBW_DATA_DIR` environment variable.

## Data folder

`sbw.db` (SQLite index of edits), `edits/<id>/edit.json` (one edit's storyboard), `edits/<id>/media/...` (video and frames uploaded by `python tools/sbw.py --server URL push edits/<id>`).

## Migrate

Stop the server, copy the whole data folder to the new machine, point `--data` (or `SBW_DATA_DIR`) at the copy, start again.

## Accounts

Create the owner once on the server (the password is read from stdin, at least 8 characters; only one owner is allowed):

    python server/app.py --data DIR create-owner --name NAME

Create an agent upload token (the token is printed once to stdout; only its hash is stored, several tokens are allowed):

    python server/app.py --data DIR create-agent-token --name NAME

`tools/sbw.py` sends the token as `Authorization: Bearer ...`. Token sources, in priority order: the `SBW_TOKEN` environment variable, the file named by `SBW_TOKEN_FILE`, then `tools/sbw-token.txt` (git-ignored).

## Auth and roles

- Login is `POST /api/auth/login` with name and password; the session is an HttpOnly `sbw_session` cookie valid for 30 days. `POST /api/auth/logout` ends it. Passwords are stored as scrypt hashes.
- The owner creates one-time invite links with `POST /api/invites` (valid 7 days). A guest redeems `POST /api/invites/<token>/redeem` with a display name and a password (at least 8 characters) and is signed in automatically.
- Every other route needs a session cookie or an agent token; anonymous requests get 401, wrong roles get 403.
- Roles: owner — everything (uploads, invites, and the later edit/review routes); invited — read edits and media only; agent — upload edit data and media, and the later restore/submit routes.
