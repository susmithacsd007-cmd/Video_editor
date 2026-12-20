# Simple • AI video editing co-pilot

Create a project, import videos, inspect their metadata and play local previews. Reopen projects from the dashboard after refreshing. [Architecture](ARCHITECTURE.md) describes future editing features. Analysis and export are outside this foundation phase.

## Windows setup

From the repository root in PowerShell with Python 3.12 and Node 24 installed, run these once.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.lock
    .venv\Scripts\static_ffmpeg.exe -version
    npm.cmd ci

The static_ffmpeg command downloads Windows binaries into the virtual environment. Skip it if both tools are already on PATH. The bundled Windows build is FFmpeg 5.0. Use a maintained build on PATH before handling untrusted footage. The dependency ranges are in requirements.txt and the tested Windows versions are in requirements.lock.

Project data defaults to data/projects.sqlite. To keep it outside OneDrive, copy .env.example to .env and set SIMPLE_DATA to a local folder outside synced directories before launch.

## Run

In one PowerShell terminal from the root run

    .venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

In a second terminal run

    npm.cmd run dev

Open http://127.0.0.1:5173 and choose New project. Enter a name and format, create the project, then import a video and refresh to see it again. Stop each process with Ctrl+C.

## Checks

    .venv\Scripts\python -m unittest -v test_foundation
    npm.cmd run build
    Invoke-RestMethod http://127.0.0.1:8000/api/health | ConvertTo-Json

The last check needs the running API. Both tool flags should be true. The automated test uses temporary storage and checks the database, docs, empty list, invalid input, creation, retrieval, missing ID and persistence across connections. The frontend build checks TypeScript and production bundling.

## API

Interactive docs at http://127.0.0.1:8000/docs. GET /api/health checks SQLite and runs both media tools with -version. GET /api/projects returns newest first. POST /api/projects accepts a name of 1–80 characters and an optional aspect of 16:9, 9:16 or 1:1. GET /api/projects/{key} returns saved project details.

## Foundation files

- src/, index.html, vite.config.js, tsconfig.json and package files implement the dashboard and dev proxy.
- backend/main.py and backend/store.py implement the API and storage service.
- test_foundation.py covers the API lifecycle.
- Requirements files, .env.example and .gitignore define the local setup.

## Media and shared contracts

Use current FFmpeg and FFprobe on PATH for footage from outside the team. The fallback binaries are for trusted demonstration clips. Keep both servers on loopback. The default data folder is inside this checkout and may sync with OneDrive. Set SIMPLE_DATA outside synced folders for private material. Existing FRAMECUT_DATA configurations still work.

POST /api/projects/{key}/media?name=sample.mp4 accepts the raw binary file. GET the collection for the library or append /{asset_id} for metadata. Append /preview.mp4 or /thumb.jpg to the asset URL for playback or the poster. Originals stay in storage and are never served by the media API. The dashboard sends files one at a time with progress. Processing runs in a thread while the request remains open. There is no resumable upload or background queue yet.

Limits per clip are 500 MiB, 600 seconds, up to 4096 × 2160 pixels by area, and 300 seconds per processing command. MP4, MOV, M4V, WebM and MKV are accepted subject to decoder support. The preview uses H.264 and optional stereo AAC within 1280 × 720. Metadata describes the source. Use short trusted clips and allow disk space for both copies.

## Foundation acceptance checks

Run from the root after setup. The browser test uses installed Chrome, ports 5194 and 8194, and a separate database under data/browser-tests.

    .venv\Scripts\python generate_contract.py
    .venv\Scripts\python -m unittest -v test_foundation test_media
    npm.cmd run build
    node_modules\.bin\playwright.cmd test

The generator refreshes src/schema.ts from FastAPI OpenAPI. The two backend tests passed for project persistence, invalid uploads, silent MP4 metadata, thumbnail, range response, project isolation and original byte equality. TypeScript and Vite passed. Chrome created a project, imported a generated MP4 with audio, reloaded the dashboard, reopened the project, verified the thumbnail and frame rate and played video past 0.5 seconds muted. Audible output, other containers and long clips remain unverified.

## Phase 2 • Timeline

Select an imported source and choose + Video, + Source audio or enter text and choose + Caption. Each appends a full-length reference on its own lane. Audio uses the selected video's soundtrack. Adding the same audio over the video doubles it, so mute video in the preview to audition the separate track. Independent music file import is outside this phase.

Click a block to select it and seek. Click the ruler or enter seconds in Playhead and press Enter. Split creates two new references at that point. Start and Move set an absolute position. In and Out are source seconds, and Trim leaves the timeline start fixed. Use the arrows to swap neighbours while retaining the gap. Duplicate appends to the lane. Delete leaves a gap. Captions have independent timing and editable text. Zoom changes the display scale. Switch between Source and Timeline above the player.

GET /api/projects/{key}/timeline returns the timeline, history and revision. POST a command with the current revision to the same URL. backend/timeline.py validates commands and stores before/after snapshots in SQLite in the same transaction as the project update. Undo and redo restore content including clip IDs. Revision always increases to reject stale writes. Editing after undo discards the redo branch. The generated src/schema.ts reflects the API.

Starts and half-open source bounds are integer microseconds. Duration equals source_out minus source_in at normal speed. Frame count is never used to infer presentation time. New proxies preserve variable presentation times. Reimport older sources if their original proxy converted frame rates. The live HTML player uses a shared clock with corrections above 80 ms. Buffering and clip changes may briefly interrupt playback. This is an interactive preview, with no frame-accurate export guarantee. Zoom, mute, selection and playhead are session controls.

Run the Phase 2 checks after the foundation setup.

    .venv\Scripts\python -m unittest -v test_foundation test_media test_timeline
    npm.cmd run build
    node_modules\.bin\playwright.cmd test

test_timeline.py checks original byte preservation, exact snapshot equality across undo and redo, history branching, persistence, stale revisions, overlap rejection, mixed frame rates and a delayed audio fixture. The variable-rate fixture preserved all video PTS and audio start within 50 ms. import.spec.js exercises the editor in installed Chrome. Browser audio quality has not been assessed by ear.
