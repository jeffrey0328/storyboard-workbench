# Storyboard Workbench

[中文](README.md)

A web workbench for planning talking-head video edits: a timeline on top and one horizontal card per shot showing the picture, subtitles, sound effects and intent, with sound-effect audition buttons, jump-to-video and a notes box per shot. Align the storyboard here first, then render; it is faster than rendering and reviewing again and again.

## How to open

No install and no server: open `index.html` from the project folder in a browser. It shows a 3D carousel of all edits; click the centre card to open that edit's storyboard page (`edit.html`), and use "← 首页" at the top left to go back. The home page searches edit names and script text; "查看全部" adds status and date filters.

## Features

- A fixed timeline with five tracks: picture, cards, sound, cuts and subtitles. The white line follows playback and a click jumps to that point.
- One horizontal card per shot: a real frame, the on-screen content, subtitles, sound audition buttons, the intent and a notes box.
- Follow-scroll during playback: the list moves only when the current shot is not fully visible; otherwise only the highlight changes.
- The page itself does not scroll; the video and timeline stay in view and only the shot list scrolls.
- Several edits in one workbench, switched from the dropdown.

## Plan

Stages are built one at a time: an edit home with sliding motion, a server with sign-in and roles, editing shots in the page, and long videos. Live preview and a render button are dropped; rendering stays in conversation. See [ROADMAP.md](ROADMAP.md) and [usage and interface decisions](docs/usage-and-ui.md).

## Adding an edit

An edit is a folder under `edits/`. Footage, frames and data stay on the local machine and are never committed. Format: `edits/README.md`.
