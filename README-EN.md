# Storyboard Workbench

[中文](README.md)

A web workbench for planning talking-head video edits: a timeline on top and one horizontal card per shot showing the picture, subtitles, sound effects and intent, with sound-effect audition buttons, jump-to-video and a notes box per shot. Align the storyboard here first, then render; it is faster than rendering and reviewing again and again.

## How to open

No install and no server: open `index.html` from the project folder in a browser. The dropdown at the top switches between edits.

## Features

- A fixed timeline with five tracks: picture, cards, sound, cuts and subtitles. The white line follows playback and a click jumps to that point.
- One horizontal card per shot: a real frame, the on-screen content, subtitles, sound audition buttons, the intent and a notes box.
- Follow-scroll during playback: the list moves only when the current shot is not fully visible; otherwise only the highlight changes.
- The page itself does not scroll; the video and timeline stay in view and only the shot list scrolls.
- Several edits in one workbench, switched from the dropdown.

## Plan

Stages are built one at a time: an edit library home, editing the storyboard in the page, live preview in the browser, a render bridge, sign-in, and long videos. See [ROADMAP.md](ROADMAP.md).

## Adding an edit

An edit is a folder under `edits/`. Footage, frames and data stay on the local machine and are never committed. Format: `edits/README.md`.
