# Framecut • AI video editing co-pilot

Phase 2 provides a local project dashboard, format selection, project details, SQLite persistence and a FastAPI service. Framecut is a working name. Import and playback start in Phase 3. See [the design](ARCHITECTURE.md) for planned features.

## Windows setup

From the repository root in PowerShell with Python 3.12 and Node 24 installed, run these once.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.lock
    .venv\Scripts\static_ffmpeg.exe -version
    npm.cmd ci

The static_ffmpeg command downloads Windows binaries into the virtual environment. Skip it if both tools are already on PATH. The bundled Windows build is FFmpeg 5.0. Use a maintained build on PATH before handling untrusted footage. The dependency ranges are in requirements.txt and the tested Windows versions are in requirements.lock.

Project data defaults to data/projects.sqlite. To keep it outside OneDrive, copy .env.example to .env and set FRAMECUT_DATA to a local folder outside synced directories before launch.

## Run

In one PowerShell terminal from the root run

    .venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

In a second terminal run

    npm.cmd run dev

Open http://127.0.0.1:5173 and choose New project. Enter a name and format, create the project, then close its details and refresh to see it again. Stop each process with Ctrl+C.

## Checks

    .venv\Scripts\python -m unittest -v test_foundation
    npm.cmd run build
    Invoke-RestMethod http://127.0.0.1:8000/api/health | ConvertTo-Json

The last check needs the running API. Both tool flags should be true. The automated test uses temporary storage and checks the database, docs, empty list, invalid input, creation, retrieval, missing ID and persistence across connections. The frontend build checks TypeScript and production bundling.

## API

Interactive docs at http://127.0.0.1:8000/docs. GET /api/health checks SQLite and runs both media tools with -version. GET /api/projects returns newest first. POST /api/projects accepts a name of 1–80 characters and an optional aspect of 16:9, 9:16 or 1:1. GET /api/projects/{key} returns saved project details.

## Phase 2 files

- src/, index.html, vite.config.js, tsconfig.json and package files implement the dashboard and dev proxy.
- backend/main.py and backend/store.py implement the API and storage service.
- test_foundation.py covers the API lifecycle.
- Requirements files, .env.example and .gitignore define the local setup.
