"""The plugin in a real browser over a real `orberad web serve` with all three plugins in
`[plugins] paths`: the concierge's scripted engine, a fake speech server and a fake microphone
that plays a generated tone. Pictures go to `tests/browser/shots/`."""

from __future__ import annotations

import sys

import pytest

import others

pytest.importorskip("playwright.sync_api")
if others.missing("concierge", "voice"):
    pytest.skip(others.missing("concierge", "voice"), allow_module_level=True)

sys.path.insert(0, str(others.tree("voice") / "src"))

from world import World


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    try:
        yield made
    finally:
        made.close()
