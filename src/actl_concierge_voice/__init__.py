"""The Concierge voice plugin of agentctl-core: talk to the concierge and hear its answers.

This module only declares. It has no speech settings of its own: where speech goes, voices,
limits and keys belong to the voice plugin. Nothing is stored or logged.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

__version__ = "0.1.0"


class _Contributor:
    id = "concierge-voice"
    owner = "concierge-voice"
    requires: tuple[str, ...] = ("concierge", "voice")

    def register(self, api: Any) -> None:
        from agentctl_core.kernel.contrib import AssetBundle, Policy, Route, SettingsSchema

        from . import routes

        api.points.contribute("core.settings", SettingsSchema("concierge-voice", "server", SCHEMA))
        handlers = routes.Handlers(api, bool(api.settings.get("default_on", False)))
        base = "/api/x/concierge-voice"
        read = Policy(role="owner")
        for path, handler, doc in (
            (f"{base}/state", handlers.state, "whether voice mode starts on"),
            (f"{base}/speech/{{turn}}", handlers.speech, "an answer as sentences to speak"),
        ):
            api.points.contribute("core.routes", Route("GET", path, handler, read, doc))
        api.points.contribute(
            "core.assets",
            AssetBundle(
                "concierge-voice",
                str(Path(__file__).resolve().parent / "static"),
                entries=("index.js",),
                css=("voice.css",),
            ),
        )


SCHEMA = {
    "type": "object",
    "properties": {
        "default_on": {
            "type": "boolean",
            "default": False,
            "title": "Voice mode starts on",
            "description": "Whether voice mode is on on a device that never chose.",
            "x-restart": True,
        }
    },
}

contributor = _Contributor()
