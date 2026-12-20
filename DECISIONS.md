# Decisions

- Keep the existing timeline commands and source IDs as the authority for every edit. Use revision checks for draft approval.
- Use the existing local analysis and an allowlisted intent router for assistant requests. No remote inference.
- Keep automatic tests and synthetic demo media separate from genuine training labels.
- Use generated sample visuals and local speech so the demo can run without external footage.
- See ARCHITECTURE.md for the original design and current implementation differences.
