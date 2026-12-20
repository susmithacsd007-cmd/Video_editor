# Phase 10 verification

- Backend regression suite passed all 12 tests, including local analysis, reference registration and annotation, grouped training on disposable fixtures, reversible edits, draft approval, rendering and export revision isolation.
- TypeScript and Vite production build passed. The sample endpoint produced a playable-format 12-second 960 × 540 MP4 with audio and Chrome imported it.
- The local base Python installation was missing. Checks used Python 3.12.10 from an isolated workspace runtime with the existing dependencies. Node ran the local TypeScript, Vite and Playwright CLIs directly.

## Reproduce

Follow INSTALL.md, then run make_fixture.ps1 with Windows PowerShell. From a terminal with the virtual environment active run the following.

    python -m unittest discover -v
    npm.cmd run build
    node_modules\.bin\playwright.cmd test demo.spec.js --workers=1

## Known limitations

The assistant maps supported phrases to local analysis results. It cannot make general creative judgments. The Learning Lab has no validated human-trained model. The sample uses Windows speech and a procedural scene. Editing is local and single-user. Quick playback omits finishing filters. Use Render preview before download. A dissolve uses a held outgoing frame. Processing speed depends on the CPU. Export supports up to 64 media instances and ten minutes. See README.md for detailed phase limits.
Chrome passed demo.spec.js in 2.6 minutes including server setup. It imported Afterglow, analysed pauses, opened references, selected Energetic, reviewed and approved a cut, duplicated a clip, changed brightness, undid and redid the change, and produced a download link. This walkthrough checks export readiness. Decoding and stream checks run separately in test_render.py.
