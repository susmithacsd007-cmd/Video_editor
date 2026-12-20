# Local installation

Use Windows, Python 3.12, Node 24 with npm and FFmpeg with FFprobe, drawtext, H.264 and AAC. Run in PowerShell from the repository root.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.lock
    npm.cmd ci
    .venv\Scripts\python setup_speech.py

If FFmpeg is absent, run .venv\Scripts\static_ffmpeg.exe -version for the bundled development fallback. Put SIMPLE_DATA in .env pointing outside synced storage for private footage. The default is data. Keep model weights at data/models/tiny or set SIMPLE_WHISPER. Install an English Windows speech voice for Afterglow.

Start the backend in terminal one.

    .venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

Start the editor in terminal two.

    npm.cmd run dev

Visit http://127.0.0.1:5173 and verify both tools at http://127.0.0.1:8000/api/health. If Python moved, recreate the virtual environment using the current interpreter. Never commit local databases, weights or generated media. Use Ctrl+C to stop both processes.
