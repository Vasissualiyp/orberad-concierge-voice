"""The plugin as the base sees it: what it declares and the class of its settings."""

from __future__ import annotations

import os
import tomllib

from orberad.testing.web import ServerProcess, pair

from conftest import REPO
from orberad_concierge_voice import SCHEMA, contributor


def test_the_manifest_needs_both_plugins() -> None:
    manifest = tomllib.loads((REPO / "plugin.toml").read_text())
    assert set(manifest["requires"]) == {"core", "concierge", "voice"}
    # the one with `openPlans`, `stop` and the answer of `openConfirm`
    assert manifest["requires"]["concierge"] == ">=0.2"
    assert manifest["python"]["dependencies"] == []
    assert contributor.requires == ("concierge", "voice")


def test_the_one_setting_is_a_harmless_switch() -> None:
    """A setting that runs, reads or writes something, or says where private data goes, would be
    x-file-only; this plugin has none."""
    assert list(SCHEMA["properties"]) == ["default_on"]
    assert SCHEMA["properties"]["default_on"]["type"] == "boolean"


def test_the_web_can_change_the_switch_and_nothing_else() -> None:
    env = {
        "ORBERAD_HOME": os.environ["ORBERAD_HOME"],
        "ORBERAD_CONTRIB": "standins:concierge,standins:voice,orberad_concierge_voice:contributor",
        "PYTHONPATH": os.pathsep.join((str(REPO / "src"), str(REPO / "tests"))),
    }
    with ServerProcess(env=env) as server:
        owner = pair(server.url, server.pair_link)
        saved = owner.post(
            "/api/settings", {"owner": "concierge-voice", "values": {"default_on": True}}
        )
        assert saved.status == 200, saved.body
        for values in ({"stt_url": "http://192.0.2.1/"}, {"tts_url": "http://192.0.2.1/"}):
            refused = owner.post("/api/settings", {"owner": "concierge-voice", "values": values})
            assert refused.status == 400, refused.body
