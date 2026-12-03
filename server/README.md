# Storyboard workbench backend

A resident server using only the Python 3 standard library. All edits, storyboard data and media live inside one data folder, so moving the server means copying that folder.

## Start

    python server/app.py --data D:\sbw-data --host 127.0.0.1 --port 8790

Without `--data` the folder comes from the `SBW_DATA_DIR` environment variable.

## Data folder

`sbw.db` (SQLite index of edits), `edits/<id>/edit.json` (one edit's storyboard), `edits/<id>/media/...` (video and frames uploaded by `python tools/sbw.py --server URL push edits/<id>`).

## Migrate

Stop the server, copy the whole data folder to the new machine, point `--data` (or `SBW_DATA_DIR`) at the copy, start again.
