# AI Video Editing Co-Pilot

Phase 1 design for review · Local desktop browser · Single user

The project is a set of instructions for playing immutable media. Analysis proposes changes. Only an explicit user command can change the timeline. A rendered MP4 is a derivative that can always be rebuilt from a saved revision.

## System architecture

```mermaid
flowchart LR
  U[React + TypeScript browser] -->|HTTP JSON and multipart| A[FastAPI on loopback]
  A --> S[Project and storage services]
  S --> D[(SQLite)]
  S --> F[(Local project directories)]
  D -->|queued jobs| W[One Python worker process]
  W -->|progress and results via services| D
  W --> M[FFprobe and FFmpeg]
  W --> V[PySceneDetect and OpenCV]
  W --> T[faster-whisper CPU]
  F <--> W
  A -->|range responses| U
```

Use Vite, Tailwind and Lucide for the frontend. The API owns validation and persistence. A separate local process claims one job at a time in a short SQLite transaction. This bounds CPU and memory use without adding a queue server. Never hold a write transaction during decoding. Poll job state about once per second. On worker restart, mark orphaned running jobs interrupted and offer retry. Use stage names when progress cannot be measured.

## Components

```mermaid
flowchart TD
  Dashboard --> Editor
  Editor --> Library[Import and source player]
  Editor --> Review[Analysis, assistant and review]
  Editor --> Tracks[Timeline, inspector and history]
  Editor --> Output[Composition player and export]
  Library --> Assets[Asset service]
  Review --> Reports[Report and suggestion service]
  Reports -->|approved command only| Engine[Timeline command handler]
  Tracks --> Engine
  Engine --> Repo[Revision repository]
  Output --> Plan[Render planner]
  Repo --> Plan
  Assets --> Analysis[Analysis worker]
  Analysis --> Reports
  Plan --> Encode[FFmpeg worker]
```

Use one editor shell with a top save/history bar, left tool tabs, central HTML5 player, right inspector and bottom scrollable tracks. The ruler maps seconds to pixels at the selected zoom. Dragging edits a temporary view. Releasing submits one command. Show saved only after the server acknowledges it. Distinguish source playback, suggestion audition and rendered revision explicitly.

## Data flow

```mermaid
flowchart TD
  File[Selected file] --> Stage[Stream to temporary file and check size]
  Stage --> Probe[Probe streams and attempt decode]
  Probe -->|invalid| Error[Explain failure and remove temporary file]
  Probe -->|valid| Media[Immutable asset and metadata]
  Media --> Proxy[Thumbnail, contact sheet and playback proxy]
  Media --> Audio[Timestamped PCM]
  Media --> Frames[Presentation ordered frames]
  Audio --> Words[Speech and silence intervals]
  Frames --> Scenes[Scenes, blur and possible shot changes]
  Words --> Report[Source time report]
  Scenes --> Report
  Report --> Proposals[Candidate commands with evidence]
  Proposals --> Review{User decision}
  Review -->|reject| Record[Record decision only]
  Review -->|approve| Validate[Validate against current revision]
  Media -->|user adds clip| Validate
  Manual[Manual edit] --> Validate
  Validate --> Revision[New timeline revision and operation]
  Revision --> Graph[Resolve originals and compile filter graph]
  Graph --> Preview[Low resolution preview]
  Graph --> Export[Final MP4]
```

## Decoding and analysis

1. Stream uploads in bounded chunks. Check size, allowed container and actual streams. Store generated IDs under a project directory. Keep display names out of paths. Probe stream time bases, start times, duration, nominal and average frame rates, dimensions, rotation, audio layout and codecs. Verify decodability. A successful probe alone cannot guarantee a clean file. Surface later decode failures with the affected asset.
2. Demux compressed packets and decode in presentation order. For reliable variable frame rate timing use a timestamp-aware FFmpeg binding such as PyAV for the frame iterator. Convert presentation timestamps to seconds using each stream's time base and subtract a **shared** asset origin. Keep audio offsets. Decode forward from an earlier keyframe when seeking. Never infer variable frame rate timestamps from frame index divided by average FPS. Flag missing or inconsistent timestamps for normalization or reject the asset with an explanation.
3. Apply orientation and downscale frames for analysis. Feed consecutive BGR frames to a PySceneDetect content detector, retaining a frame-index-to-time map including delayed detector results. Threshold changes in colour and intensity, enforce a minimum scene duration and close the final scene at the media end. Each boundary starts the next half-open interval. Even a file with no cuts has one scene. Save a representative thumbnail near each midpoint and assemble a contact sheet.
4. Separately sample around twice per second and on each side of boundaries. Compare OpenCV colour histograms and spatial edge patterns across stable windows. A large persistent composition difference can flag a *possible shot change*. Flashes, pans and lighting can fool this heuristic. A scene boundary alone proves no camera change. Sustained low Laplacian variance can flag possible blur for review. Calibrate on sample clips before setting defaults.
5. Extract mono 16 kHz PCM with FFmpeg for analysis only. Map sample offsets back through the stream offset. Run configurable faster-whisper (start with tiny, CPU int8) with voice activity detection and segment timestamps. Run silencedetect separately, initially below −35 dB for at least 0.6 seconds. Close trailing silence at EOF. Suggest gaps of at least 1.2 seconds with 0.15 seconds of speech padding on either side. Subtract recognized speech and suppress ambiguous overlaps. These are tunable starting values. Missing audio means unavailable audio analysis. Missing model means silence and scene analysis can still run. Never classify all non-silent sound as speech.
6. Save results per asset and analysis version. Intersect candidate spans with each active clip's source range. Deduplicate overlaps and attach evidence, thumbnail, confidence category and proposed change. Flag repeated phrases only as possible retakes. Offer grouping by scene as markers, transcript captions, optional dissolves at suitable joins and modest brightness changes for dark scenes. Preview a temporary revision before approval. Recompute stale proposals after edits. Never silently approve a batch.
7. Map assistant phrases to an allowlist. Pauses filter cut proposals, scenes and speaking show timestamped results, captions propose timed text, energetic suggests shorter pauses, highlights rank speech-rich scenes with visible criteria. Ranking cannot determine storytelling quality. Unsupported requests return guidance. No generated shell commands.

## Timeline contract

Use Pydantic discriminated unions for operations and effects. Generate TypeScript types from OpenAPI. Use finite seconds at the API boundary and integer microseconds in persisted edit calculations, rounding only at defined boundaries. Keep frame rate rational. All intervals include the start and exclude the end.

| Model | Proposed fields |
|---|---|
| Project | id, name, createdAt, updatedAt, currentRevision, timeline |
| MediaAsset | id, projectId, displayName, kind, duration, dimensions, fps, stream metadata, hash, status, derivative IDs |
| Scene | id, mediaId, start, end, thumbnailId |
| SpeechSegment | mediaId, start, end, text, optional timed words |
| SilenceSegment | mediaId, start, end, thresholdDb |
| ShotChange | mediaId, time, evidence, confidence |
| EditSuggestion | id, analysisId, baseRevision, clipId, sourceStart, sourceEnd, reason, confidence, thumbnailId, typed command, status |
| Timeline | projectId, revision, aspect, fps, tracks, transitions, markers |
| Track | id, kind (video, music, caption), enabled, ordered items |
| TimelineClip | id, mediaId, trackId, sourceIn, sourceOut, start, duration, speed, volume, enabled, effects, transitionIds |
| Effect | id, kind, validated parameters, enabled |
| Transition | id, leftClipId, rightClipId, kind, duration |
| Caption | id, trackId, start, end, text, fontSize, colour, position, optional linkedClipId and source interval |
| EditOperation | id, type, target, before, after, timestamp, approval, suggestionId if applicable |
| ExportJob | id, projectId, revision, settings, status, stage, progress, outputId, error |

Start with one primary video lane including source audio, independent music lanes and a caption lane. This allows simultaneous music, speech and text. Defer stacked video compositing. Require project ownership, matching track types, unique IDs, nonnegative starts, 0 ≤ in < out ≤ asset duration, speed 0.5–2, volume 0–2 and positive duration. Reject same-lane overlaps except declared dissolves. Disabled clips leave gaps. End time is the latest enabled item end. Require video for export.

For constant speed r, source in a, out b and timeline start T:

- Duration = (b − a) / r. Derive it on the server.
- Timeline time t maps to source a + (t − T) × r.
- Source time s maps to timeline T + (s − a) / r. Apply separately to each occurrence of a reused asset, including analysis markers and captions.

Example with source [10, 22), start 5 and speed 1.5×. The clip plays on [5, 13). Splitting at timeline 8 gives source 14.5. The two new IDs reference [10, 14.5) and [14.5, 22) at starts 5 and 8. Their durations are 3 and 5 seconds.

| Command | State change |
|---|---|
| Split | Require an interior point. Replace one instance with two. Preserve source references and static effects. Keep outer fades and links on their original edges. Reject splits inside fades or dissolves until explicitly adjusted. |
| Trim | Change source in or out, keep start fixed, derive duration and validate neighbours. |
| Move | Change timeline start only. Reorder by explicitly previewing and committing new starts for affected neighbours. |
| Delete or duplicate | Remove an instance and incident transitions, leaving a gap, or copy under a fresh ID at a valid position. Keep original bytes. |
| Approve pause removal | Split at both boundaries, omit the middle and show the exact shift of subsequent primary clips before approval. Shift linked captions, clip or split intersecting cues and keep independent music and manual captions anchored. Offer gap-preserving removal. Reject invalid joins. |
| Change speed or effects | Recalculate duration and linked cues for speed. Validate effects against new length. Reject collisions with an actionable message. |

Removing source [16, 19) in the unsplit example removes timeline [9, 11). With ripple approved, source 19 resumes at timeline 9 and the clip sequence ends at 11. The music continues uninterrupted.

## History and storage

Keep a single linear history per project. In one transaction check expected revision, validate the typed command, compute a new immutable snapshot, record before and after, update any decision and advance the cursor. Undo restores before, redo restores after, including suggestion status and linked items. Rejection records a reversible decision with identical timeline content. A new command after undo discards the redo branch from active history. Increment a separate revision counter even on undo to detect stale clients. Return conflict on revision mismatch. Keep render inputs pinned to snapshots. Removing library items hides them reversibly and preserves references needed by history.

SQLite schema outline, with PK primary key and FK foreign key:

- projects(id PK, name, revision, cursor, state_json, created_at, updated_at)
- assets(id PK, project_id FK projects, storage_key UNIQUE, sha256, metadata_json, status)
- analyses(id PK, asset_id FK assets, version, settings_json, report_json, created_at)
- suggestions(id PK, analysis_id FK analyses nullable, project_id FK projects, base_revision, proposal_json). Decision state lives in project snapshots.
- operations(id PK, project_id FK projects, sequence, type, target, before_json, after_json, approval, suggestion_id FK suggestions nullable, created_at, UNIQUE(project_id, sequence))
- jobs(id PK, project_id FK projects, kind, revision, input_json, status, stage, progress, output_key, error, updated_at)

Index foreign keys and job status. Enable SQLite foreign keys per connection. Keep originals, proxies, thumbnails, job scratch space and exports outside the web root. Resolve only registered IDs within project storage. Bind to loopback, restrict origins and reject unexpected hosts. Use argument arrays, local input protocols, resource limits and generated paths. Clean job-owned scratch files on failure and publish completed files atomically. Never send footage for model inference. Download model weights once with notice or supply a local directory.

## Proposed REST interface

Prefix /api/projects. P means /api/projects/{projectId}. Routes are planned. FastAPI will expose /docs and /openapi.json.

| Method | Route | Purpose |
|---|---|---|
| GET, POST | /api/projects | List recent projects or create one |
| GET | P | Open project |
| POST, GET | P/media | Multipart upload or list assets |
| GET, DELETE | P/media/{id} | Metadata or reversible library removal |
| GET | P/files/{id} | Stream authorized media or derivative with byte ranges |
| POST | P/analysis | Queue selected assets and return job IDs |
| GET | P/jobs/{id} | Progress, failure or result |
| GET | P/media/{id}/analysis | Complete timestamped report |
| GET | P/media/{id}/scenes, /speech, /silences, /shots | Individual report collections under the same media path |
| POST | P/assistant | Return filtered evidence or proposals |
| GET | P/suggestions | Review list |
| POST | P/suggestions/{id}/approve or /reject | Apply validated decision once |
| GET | P/timeline, P/history | Current state and operation history |
| POST | P/operations, P/undo, P/redo | Commit command or navigate history |
| POST | P/previews, P/exports | Queue draft, revision preview or final MP4 |

Return 202 for queued work, 413 for oversize, 415 for unsupported formats, 422 for invalid operations and 409 for stale revisions. Include structured errors and enforce project ownership on all nested IDs.

## Rendering and technical risks

Compile the saved revision into a bounded FFmpeg filter graph. Preview and export share the planner. Use a low resolution proxy for immediate source browsing and render a 540p composition on request. Cache by revision, draft parameters and settings. Invalidate the displayed preview on edits.

1. Resolve originals and decode from a preceding keyframe. Trim by timestamps on the common asset clock, preserving any initial audio delay with silence. Reset clip timestamps and divide video presentation times by speed. Apply atempo to audio. Quantize absolute timeline boundaries to project frames and audio samples, then subtract endpoints to avoid cumulative rounding drift.
2. Store normalized crop rectangle, quarter-turn rotation, zoom factor, brightness, contrast, saturation and fade lengths as typed values. For example a saturation effect with factor 0 produces grayscale. Validate crop bounds, positive zoom, even output dimensions and fade lengths. Apply orientation, rotation, crop, centre zoom, scale and pad to the selected aspect, then colour adjustment and fades. Normalize frame rate, time base, pixel format and sample aspect before joins.
3. Insert black and silence for gaps. Concatenate hard cuts. A dissolve is an explicit overlap d between adjacent clips. Preview the resulting earlier start of the right clip and any downstream shift before approval. Require d shorter than both clips and disallow intersecting transitions. Use xfade at the overlap start relative to the assembled stream and acrossfade for matching audio. Never subtract d twice.
4. Supply silence for missing streams, normalize to stereo 48 kHz, apply gain, mute and audio fades. Position music by sample delay, mix with source sound and limit peaks. Render linked or manual captions after compositing using a generated ASS file with escaped user text, bundled font, size, colour and alignment. Check subtitle filter and font availability during setup.
5. Encode H.264/AAC MP4 with fast start. Offer 720p and 1080p, landscape, portrait and square, 24/25/30 fps and mapped quality presets. Parse encoded time against planned duration. Verify output streams and duration before exposing download.

Main risks are timestamp drift, expensive CPU transcription, false cuts, stale previews and overly complex graphs. Use visible timecode and tone fixtures, short demo inputs, cached reports, individual review and revision checks. Start with a bounded clip count and measure before increasing it. Defer multicamera waveform alignment, speaker identification and semantic highlight selection. No paid API is needed for the proposed pipeline, including transcription, captions or rule-based assistant. Offline transcription requires local weights.

## Delivery plan and acceptance gates

Two developers can split web and backend work. A third can own media processing and fixtures. With two people, backend owns processing and both share testing. Work in phase order. Record changed files, commands, evidence and failures at each gate. Resolve critical failures before advancing.

| Phase | Web | Backend and media | Exit check |
|---|---|---|---|
| 1 Design | Review flows | Check model and timing | Team approves scope |
| 2 Foundation | Vite dashboard | FastAPI health, SQLite, configuration, FFmpeg capabilities | Start both apps, reload a project and check health |
| 3 Import | Drop zone, progress, library and player | Probe, hash, thumbnail, proxy | Play two fixtures, reject corrupt input and verify hashes |
| 4 Analysis | Progress and evidence overlays | Frame, silence and speech pipeline | Compare known cuts, words and pauses, handle silent video and absent model |
| 5 Review | Assistant and proposal cards | Persist decisions and minimal reversible cut command | Preview source interval, reject unchanged, approve once and undo |
| 6 Timeline | Tracks, ruler, zoom and inspector | Full command set, history and linked cues | Check split source frames, trim, move, duplicate, delete and exact undo/redo after reload |
| 7 Effects | Audio, caption and effect controls | Validate typed settings and filter fragments | Check pixels, gain, caption timestamps and fade endpoints on fixtures |
| 8 Export | Preview and export jobs | Assemble graph and encode | Decode output, compare frames, tones, cue timing and duration within one frame, rehash originals |
| 9 Demo | Empty states, recovery and sample project | Package fixtures, setup guide and report | Rehearse offline from a clean setup and document measured limits |

Proposed faculty walkthrough: import a team-recorded spoken clip with a known pause and cut, inspect evidence, reject one suggestion, approve another, undo and redo, split manually, add a caption and quiet music, render preview, export and compare with the untouched source. Use synthetic colour bars with frame labels and tones for repeatable timing checks alongside the spoken fixture.

## Phase 1 status

Design only. Changed file is ARCHITECTURE.md. From the repository root use PowerShell to inspect the design and prerequisites.

    Get-Content -Raw ARCHITECTURE.md
    Get-Command python,node,ffmpeg,ffprobe

Python and Node were found. FFmpeg and FFprobe were absent from the shell search path. Resolve during foundation setup. No application, API or media test suite exists yet.

## Phase 10 • implemented integration

The original plan above is historical. The current prototype runs the API and bounded thread queues in one process. Analysis and renders use separate workers. SQLite retains project snapshots and reports. See DATABASE.md and API.md for actual names, units and routes.

```mermaid
flowchart LR
  Sample[Local Afterglow generator] --> Import[Upload and probe]
  Import --> Monitor[Source player]
  Monitor --> Analysis[Local analysis]
  Analysis --> Assistant[Filtered events and cut proposals]
  Assistant --> Draft[Creative draft]
  Catalogue[Measured profiles and presets] --> Draft
  Draft -->|Explicit approval| Timeline[SQLite timeline and undo history]
  Timeline --> Render[FFmpeg revision snapshot]
  Render --> Output[One MP4 for review and download]
  Analysis --> Lab[Raw footage annotation]
  Lab --> Split[Recording-group splits]
  Split --> Model[Optional NumPy classifier]
  Model --> Lab
```

## Studio clocks and review

The editor refreshes revision-bound proposals on completed reports. The clip maps source microseconds to project time by subtracting the scaled source-in timestamp from the scaled source timestamp and adding the project start. Speed changes shift subsequent clips on the same lane. Source trims, cuts, shot markers, transcript placement and speech intervals share this mapping. FFmpeg uses setpts plus atempo. Motion and joins run on the output clock. The rendered monitor follows native media time and the timing player uses the project clock.
