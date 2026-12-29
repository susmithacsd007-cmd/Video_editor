# Simple · Faculty demo

[Install](INSTALL.md) · [Run the demo](FACULTY_DEMO.md) · [Architecture](ARCHITECTURE.md) · [API](API.md) · [Database](DATABASE.md) · [Tests and limitations](TEST_REPORT.md)

Choose Open sample project to generate Afterglow. Import and analyse footage, review creative choices, approve changes and render the timeline. Use the right panel for assistant commands, editing tools, references and export.

# Simple • AI video editing co-pilot

Create a project, import videos, inspect their metadata and play local previews. Reopen projects from the dashboard after refreshing. [Architecture](ARCHITECTURE.md) describes future editing features. Choose Analyse source to inspect footage. Use Render preview to review and download a saved timeline.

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

Select an imported source and choose + Video, + Source audio or enter text and choose + Caption. Each appends a full-length reference on its own lane. Audio uses the selected video's soundtrack. Adding the same audio over the video doubles it, so mute video in the preview to audition the separate track. Import MP3, WAV, FLAC or M4A files through the same picker for background music.

Click a block to select it and seek. Click the ruler or enter seconds in Playhead and press Enter. Split creates two new references at that point. Start and Move set an absolute position. In and Out are source seconds, and Trim leaves the timeline start fixed. Use the arrows to swap neighbours while retaining the gap. Duplicate appends to the lane. Delete leaves a gap. Captions have independent timing and editable text. Zoom changes the display scale. Switch between Source and Timeline above the player.

GET /api/projects/{key}/timeline returns the timeline, history and revision. POST a command with the current revision to the same URL. backend/timeline.py validates commands and stores before/after snapshots in SQLite in the same transaction as the project update. Undo and redo restore content including clip IDs. Revision always increases to reject stale writes. Editing after undo discards the redo branch. The generated src/schema.ts reflects the API.

Starts and half-open source bounds are integer microseconds. Duration equals source_out minus source_in at normal speed. Frame count is never used to infer presentation time. New proxies preserve variable presentation times. Reimport older sources if their original proxy converted frame rates. The live HTML player uses a shared clock with corrections above 80 ms. Buffering and clip changes may briefly interrupt playback. This is an interactive preview, with no frame-accurate export guarantee. Zoom, mute, selection and playhead are session controls.

Run the Phase 2 checks after the foundation setup.

    .venv\Scripts\python -m unittest -v test_foundation test_media test_timeline
    npm.cmd run build
    node_modules\.bin\playwright.cmd test

test_timeline.py checks original byte preservation, exact snapshot equality across undo and redo, history branching, persistence, stale revisions, overlap rejection, mixed frame rates and a delayed audio fixture. The variable-rate fixture preserved all video PTS and audio start within 50 ms. import.spec.js exercises the editor in installed Chrome. Browser audio quality has not been assessed by ear.

## Phase 3 • Simple Intelligence

From the repository root with the existing Windows virtual environment, install the updated dependencies and download the public [Systran faster-whisper tiny weights](https://huggingface.co/Systran/faster-whisper-tiny) once.

    .venv\Scripts\python -m pip install -r requirements.lock
    .venv\Scripts\python setup_speech.py
    .venv\Scripts\python -m uvicorn backend.main:app --port 8000

Run npm.cmd run dev in a second terminal. In Source, choose a video and click Analyse source. Follow the stage indicator, expand Contact sheet, filter results and click an event to seek. Reopening a project retrieves the saved report. Analysis never edits the timeline.

Set SIMPLE_WHISPER to another local faster-whisper model directory to change models. Default data/models/tiny is relative to the repository even with custom project storage. Inference uses CPU int8. Media stays local to the application. The model setup contacts Hugging Face and sends no media. Missing weights leave voice detection and visual results available. Use a non-synced data directory to avoid OS cloud backup.

POST /api/projects/{key}/media/{asset_id}/analysis queues a run. GET the same path for progress or the saved SQLite report, with start and end in source seconds. GET /sheet or /0, /1 etc. appended to that URL returns JPEGs. One thread handles queued work. Run one API process. Restarting interrupts jobs and requires resubmission. Stage progress is approximate.

- PyAV decodes the timestamped proxy. PySceneDetect compares every frame at reduced resolution (content threshold 22). Cuts closer than 200 ms are merged. OpenCV samples up to about 8 times per second. The sheet shows up to 12 scenes, with individual thumbnails available for all scenes.
- A persistent histogram change across a boundary suggests a shot change. Partial palette overlap is only a weak clue for a possible viewpoint change. Lighting, graphics and edits can trigger false matches. No camera or speaker is identified. Low Laplacian variance with sufficient contrast and repeated optical flow reversals flag possible blur and shake. Slow focus shifts and deliberate motion can be misclassified.
- FFmpeg extracts mono 16 kHz audio from the original and aligns it to source time. Silence is below −35 dBFS RMS for 600 ms. Silero VAD gaps of at least 1.2 seconds between speech spans are pause candidates. Whisper segment timestamps and text are estimates. Similar transcripts of at least four words in the previous 30 phrases can indicate repeated takes. Repeated wording may be intentional.

### Verification

Generate the local Windows speech fixture before running the tests. Use an English system voice and the default tiny model.

    powershell.exe -NoProfile -File make_fixture.ps1
    .venv\Scripts\python -m unittest -v test_foundation test_media test_timeline test_analysis
    .venv\Scripts\python generate_contract.py
    npm.cmd run build
    node_modules\.bin\playwright.cmd test --workers=1

The controlled fixture has a 5-second cut and two identical spoken phrases. Additional local checks used [OpenCV street footage](https://github.com/opencv/opencv/blob/4.x/samples/data/vtest.avi) and [Whisper speech test audio](https://github.com/openai/whisper/blob/main/tests/jfk.flac) combined for testing. These files are not distributed. A continuous 795-frame sample produced one scene. Controlled frame shifts and Gaussian blur triggered the corresponding estimates. These checks do not measure accuracy across arbitrary footage.

## Phase 4 • Suggested cuts

Analyse a source and add it with + Video. Cuts refresh automatically when the selected video finishes analysis. Refresh suggestions is also available. Proposals exist only for complete candidate ranges inside a video clip. A scene change alone never suggests removing content.

Review each card's file and media ID, source range, timeline position, duration, reason and confidence. Preview cut plays the proposed removal from the source proxy. Approve or reject one card, or select a group and apply one decision. Select all includes every pending card across the project. A batch is a single history entry. Undo and redo restore the clips and review decisions together.

Approval removes the selected source intervals and shifts later video earlier by the duration removed. Separate audio and captions remain anchored and can need realignment. Rejection hides a proposal on that occurrence. Another copy of the same source is reviewed independently. Both actions persist. Source bytes stay unchanged.

Quiet intervals and voice gaps must last at least 1.2 seconds. Both retain 150 ms on each edge. Detected speech and transcript overlaps suppress pause cuts. High confidence means agreement between silence and voice gap evidence, medium means silence alone, and low means an inferred gap or a possible repeat, blur or shake. These categories describe evidence, not creative value. Review low confidence ranges for important speech or intentional motion.

GET /api/projects/{key}/timeline returns pending suggestions with microsecond timestamps. POST to that URL with the returned revision, action approve or reject and suggestions containing an array of selected IDs. Use fresh IDs after every decision. The server reconstructs valid operations from the saved analysis and current clip references inside the edit transaction. Stale selections return 409. Duplicate IDs, overlapping removals and emptying a whole clip return 422. Refresh before retrying. A changed report can generate new proposals. Select at most 500 per request.

Run after the Phase 3 fixture and model setup.

    .venv\Scripts\python -m unittest -v test_suggestions test_foundation test_media test_timeline test_analysis
    npm.cmd run build
    node_modules\.bin\playwright.cmd test --workers=1

## Phase 5 • Finishing and export

Select a timeline block and change its properties below the ruler. Save properties records one undoable command. Video controls adjust brightness, contrast, saturation, centered zoom, symmetric crop per side, rotation and fades. The incoming clip owns the join and duration. A hard cut, fade through black or dissolve applies between touching video clips. Dissolve blends the outgoing held frame with moving incoming footage, preserving timeline length and avoiding exposure of discarded frames. Joins are visual only. Set audio fades separately.

Import music with the media picker and choose + Background music. It plays once on the audio lane. Trim it to avoid extending the project. Volume 1 means original gain. Use Mute clip for saved silence. The quick player's mute is temporary. Source sound and separate music mix at 48 kHz with peak limiting.

Analyse spoken footage and choose Add transcript captions after adding the video. Use an empty caption lane or non-overlapping ranges. Select a caption to edit text, size, colour and placement. Segment-level transcript cues can repeat across a split through a phrase. Check wording, wrapping and timing before exporting.

Play timeline is a rough source player. Render preview composes the saved revision with FFmpeg from the originals, including effects, transitions, audio and captions. Download MP4 retrieves that same file. Output is H.264/AAC at 30 fps in landscape 1280×720, portrait 720×1280 or square 720×720. The prototype limits renders to ten minutes and 64 video/audio instances. FFmpeg needs drawtext and a usable font. A request can take several minutes. Generated previews and downloads remain in the local renders folder until manually cleared. A new edit hides the previous output.

## Phase 6 • Reference library

The bundled backend/references.json contains measurements and attribution for 32 distinct WebM files from Wikimedia Commons, selected for explicit CC0, CC BY or CC BY-SA labels, available creator metadata, 3–90 second duration and size under 24 MB. The three source categories are [waterfalls](https://commons.wikimedia.org/wiki/Category:Videos_of_waterfalls), [cooking](https://commons.wikimedia.org/wiki/Category:Videos_of_cooking) and [trains in Germany](https://commons.wikimedia.org/wiki/Category:Videos_of_trains_in_Germany). Each entry retains the original file page, author credit, licence link, media URL and SHA-256. Media is excluded from Git. Metadata reflects source declarations. No platform engagement data or private creator submissions were supplied.

At startup Simple seeds SQLite from this catalogue. Use Reference library to inspect each source, annotate captions, effects, transitions, hook and notes, then mark human review status. Blank fields mean unknown. Catalogue annotations are shared locally. For your own authorised footage, select an imported video, analyse it, then register it with rights and creator details. URLs are metadata only. No scraper or platform credentials are needed.

For offline batch measurement, put permitted WebM files named by numeric ID next to a JSON array matching the catalogue metadata. Run the following with the manifest and a separate output path.

    .venv\Scripts\python build_references.py data/commons/manifest.json data/measured.json

Batch analysis samples up to about 10 frames/s for PySceneDetect and measures audio RMS where present. User imports reuse the full analysis report. Mean shot length is duration divided by detected cuts plus one. Each category profile reports median shot length, mean cuts/minute and source IDs. Detected boundaries can reflect motion or flashes. The 32 examples include 18 train, nine waterfall and five cooking clips. Fourteen had one or more detected cuts. This small convenience sample does not represent social platform performance. No causal claims about popularity are supported.

## Phase 7 • Creative choices

After analysis, add a video, open Creative choices and compare the six manually authored presets with the three measured categories. The small bars illustrate target spacing over twelve seconds. Category data supplies only pacing. Additional grades, zoom and joins are creative options. Select a target spacing, opening, grade, transition, caption treatment, imported music and explicit cuts. The planner splits near observed scene or voice starts at least 80% of the requested interval apart. It can leave a continuous shot intact. Opening changes rotate the first clip at a detected event. Existing independent audio and captions stay anchored unless replacement is selected.

Review draft lists the proposed order and changes. Preview full draft renders the proposed composition including its ending. Neither writes timeline edits. Approve draft checks the revision and recalculates the proposal fingerprint. Approval is one undoable history entry. Undo to compare another style on the same starting timeline. Applying another preset directly builds on existing edits.

### Verification

Complete the model and fixture setup above, then run these from the repository root.

    .venv\Scripts\python -m unittest discover -v
    npm.cmd run build
    node_modules\.bin\playwright.cmd test --workers=1

The renderer test checks decoded pixel colours, fades, a styled cue, separate tone frequencies and mute. The library test checks consent, annotation and profile generation. The choices test compares draft properties, previews portrait footage, rejects a mismatched proposal, approves a combination and checks exact undo.

## Phase 8 • Learning Lab

Run the updated installation command before using the lab.

    .venv\Scripts\python -m pip install -r requirements.lock

Import authorised raw footage, analyse it and expand Learning Lab in Source. Preview each timestamped segment. Give the original recording a stable ID. Reuse the ID for excerpts, alternate encodings and related takes from the same recording session. Confirm permission and label retain, review or suggest removal. Clear reverses a label. This local SQLite pool spans all projects under the same data directory. Keep evaluation footage and real project data separate from browser test storage.

The lab samples raw footage across the whole video, including speech and ordinary footage, not only proposed cuts. It uses analysis boundaries and approximately five-second subdivisions. Features are duration, voice coverage and boundaries, silence and pause seconds, scene boundaries, shot length, blur, shake and repeat coverage. No ID, label, engagement count or prior prediction is an input. Existing edit history cannot establish removal ground truth, so only explicit human raw-footage labels are used. Label before expanding Compare recommendations to reduce anchoring. Recheck annotations if changing analysis versions.

Run each step from the repository root. The CLI rebuilds the same content-addressed dataset from the current annotation pool each time. Finish labelling before a run.

    .venv\Scripts\python -m backend.learning prepare
    .venv\Scripts\python -m backend.learning train
    .venv\Scripts\python -m backend.learning evaluate

The prototype requires at least 45 distinct labelled intervals across nine independent recording IDs. Each class needs at least five training examples and one validation and test example. These are experiment gates, not statistical guarantees. Exact duplicates use original SHA-256. Conflicting tags or labels block preparation. Manually group related footage, since hashes cannot detect re-encodes. A fixed seed (42) partitions recording groups with roughly 20% each for validation and test. The scaler fits only training data. Balanced logistic regression compares three regularisation strengths by validation macro recall. The test set is reserved for final comparison with a fixed silence and quality rule. Avoid tuning on the test report or repeatedly selecting favourable splits.

Under the local data directory, lab/<version>/ contains train.json, validation.json, test.json, model.json and evaluation.json after successful evaluation. Model metadata records schema, feature order, scaler, coefficients, NumPy version and validation score. Per-class precision is correct predictions divided by predictions, null if none. Recall is correct predictions divided by labelled examples. False positives count incorrect predictions of that class. Inspect removal false positives carefully.

Only after reviewing the comparison, opt into predictions locally with the command below. Refresh segments to see the active version and compare predictions. Predictions are advisory and never change clips. Move lab/active.json out of that directory to return to rules only.

    .venv\Scripts\python -m backend.learning activate

Initial data audit found zero eligible labels and zero recordings. No trained model is included. Precision, recall and false positives for real footage are unavailable for both methods. Temporary synthetic unit fixtures exercise the pipeline and are excluded from reported performance. The finished Commons catalogue cannot reveal discarded raw intervals.

## Phase 9 • Export verification

Choose portrait 9:16, landscape 16:9 or square 1:1 at project creation. Save timeline changes and choose Render preview. The API queues a revision snapshot with POST /api/projects/{key}/renders/jobs?revision=N. The UI polls GET /api/projects/{key}/renders/jobs/{id} for queued, encoding, failed or done. The percentage uses FFmpeg encoded time over composition duration and reaches 100 after the encoder succeeds. Only then does Download MP4 appear. The preview and download point to one H.264/AAC file. Source proxies and short creative drafts remain separate.

Run a single API process. Jobs are in memory, so restarting the API loses job status. Changing the revision hides the old preview. Wait for export before leaving the editor to keep its download link. The basic renderer limits and transition behaviour above still apply.


## Studio workflow

1. Import a video and click **+ Video**. Run **Analyse source**. If you analyse first, use **Add analysed video to review cuts**. Selecting a source loads its shot markers.
2. Click a coral band to review a removal. Preview cut plays the original candidate. Adjust source range uses absolute seconds in the original recording. Approve adjusted cut applies only that range. Batch approval uses the original candidates. Aqua pins select a possible shot change. Refine Playhead (s) and press Split to keep both sides.
3. Select a clip and open Effects. Save properties writes a history entry. Use Still, Hard cut, Static or zero fade duration to remove individual effects. For titles, add a caption, trim its source length, move it to the opening or ending and choose Rise or Fade in. The caption lane allows one cue at a time.
4. Import your own authorised music, add it as background music, trim it and save volume, fades and optional speech lowering. Fit saved audio to video restarts the single selected audio range at zero, repeats and trims to the video end. Undo before fitting again. Creative choices can propose this placement before approval.
5. Timeline playback is for timing. **Export → Render preview** shows the full composition in the central monitor. Download MP4 saves that same file. Use the rendered player's scrubber to inspect effects. Changing the timeline requires a new render.

Keep short demonstrations within 600 seconds and 64 combined video and audio clips. Draft previews now render the entire sequence and can take time. Watch disk space as renders persist locally. No supplied or automatically sourced music is required.
