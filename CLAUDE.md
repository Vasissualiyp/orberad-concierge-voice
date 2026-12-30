# orberad-concierge-voice

A plugin for orberad (`plugin.toml`, `src/orberad_concierge_voice/`). It uses only the interfaces documented in the
base's `docs/interfaces.md` and in the "For other plugins" sections of `concierge` and `voice`; it never edits them and
never imports them.

- Checks: `scripts/check fast` before every commit, `scripts/check e2e [files]` for the browser.
- `scripts/sizes` runs in `scripts/check fast`.
- Python modules at most 400 lines, JavaScript modules at most 400 (600 fails), functions at most 80.
- Voice never confirms a plan, never sends to an agent and calls no plan route (`tests/test_rails.py`).
- Nothing about speech is stored or logged. No speech settings here: they are the voice plugin's.
- A setting that runs, reads or writes something, or says where private data goes, is `x-file-only`.
- Examples use `alice`, `box1`, `demo-project`, `192.0.2.x` and `example.com`; no personal data anywhere.
- Tests never start a real model or a real agent and never reach a real speech service.
