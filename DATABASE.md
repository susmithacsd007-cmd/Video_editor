# Local storage

SQLite lives at SIMPLE_DATA/projects.sqlite. All tables are created by service initialization. Back up the entire data folder while the app is stopped to retain originals and metadata together.

| Table | Identity and purpose |
|---|---|
| projects | id, name, aspect, timestamp, revision and canonical state_json |
| assets | id and project_id with source metadata JSON |
| reports | asset ID and latest completed analysis result JSON |
| edits | sequential id, project, action, target, previous and following snapshots, applied flag and timestamp |
| style_refs | project and reference ID with metadata JSON. The shared catalogue uses the * namespace |
| labels | asset and source interval, recording group, content hash, features, label and schema |

The project revision changes even on undo. New edits discard pending redo entries. Analysis and rendering queues live in process memory. Originals and previews use media/{project}/{asset}. Exported files use renders/{project}. Lab artifacts use lab/{version}. The active model is optional. There is no cloud database or automatic media cleanup.
