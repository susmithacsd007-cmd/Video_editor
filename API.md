# HTTP interface

Run the API and use [Swagger](http://127.0.0.1:8000/docs) or [OpenAPI](http://127.0.0.1:8000/openapi.json) for exact payloads. Regenerate src/schema.ts with python generate_contract.py in the active environment.

GET /api/health reports SQLite and FFmpeg availability. GET /api/sample.mp4 creates or returns the local 12-second teaching clip. GET and POST /api/projects list and create projects. Below, paths are relative to /api/projects/{key}.

| Method | Path | Purpose |
|---|---|---|
| GET | / | Project detail without trailing slash |
| GET, POST | /media | List assets or stream raw bytes with name query parameter |
| GET | /media/{id} | Asset metadata. Append /preview.mp4 or /thumb.jpg for derivatives |
| POST, GET | /media/{id}/analysis | Queue analysis or fetch report. Append /sheet or /0 for imagery |
| GET, POST | /media/{id}/lab | Inspect source ranges or save a human label |
| GET, POST | /timeline | Read state or submit a revision-checked command |
| POST | /timeline/draft | Review creative choices, optionally with preview=true |
| GET, POST | /styles | Inspect profiles or register authorised analysed footage |
| PUT | /styles/{id} | Update annotations |
| POST | /renders/jobs?revision=N | Queue current composition |
| GET | /renders/jobs/{id} | Poll encoded percentage and output URL |
| GET | /renders/{token} | Stream or download MP4 |
| POST | /renders?revision=N | Blocking render used in integration tests |

Analysis uses seconds. Timeline commands use integer microseconds. Refresh stale revisions on 409. Resolve invalid ranges or missing prerequisites on 422. No assistant input is executed as code.

## Studio command extensions

On the existing timeline endpoint, approve accepts source_in and source_out in integer microseconds for exactly one current suggestion. Both bounds must be inside its clip and overlap the candidate. Suggestions now include timeline_end. The fit action requires a single audio clip and video. Video properties support speed (0.5, 1 or 2), motion (still, push, pull or focus) and slide or flash joins. Caption title accepts static, rise or fade. Audio duck uses detected speech. Creative choices accept intro (keep, push, focus or fade) and ending (keep, pull or fade). Preview renders the full draft.
