# Decisions

- Keep the existing timeline commands and source IDs as the authority for every edit. Use revision checks for draft approval.
- Use the existing local analysis and an allowlisted intent router for assistant requests. No remote inference.
- Keep automatic tests and synthetic demo media separate from genuine training labels.
- Use generated sample visuals and local speech so the demo can run without external footage.
- See ARCHITECTURE.md for the original design and current implementation differences.

## Editing and mix boundaries

Use speed presets and a separate rendered monitor to keep FFmpeg authoritative. Video cuts and speed changes leave independent music and caption positions fixed. Finish video edits before fitting music or creating transcript cues. Speech lowering uses 25% of saved track gain during detected voice or transcript spans in audible video, with hard edges. With no speech detections gain is unchanged. Dissolve and slide hold the last outgoing frame. Flash fades from white. Zoom motion uses a fixed 16% change. No beat matching, speaker recognition or learned creative decisions are claimed.
