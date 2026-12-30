"""The two routes under /api/x/concierge-voice/: owner devices only, never an agent. The answer
comes from the concierge's service `concierge.threads`; nothing is stored or logged."""

from __future__ import annotations

import re
from typing import Any

from agentctl_core.kernel import redact
from agentctl_core.kernel.errors import NotFound, Refused

from . import speakable

_TURN = re.compile(r"[A-Za-z0-9-]{1,64}")
_WORDS = {str(speakable.VOICE_WORDS): True, str(speakable.READ_WORDS): False}
# `concierge.threads` names a chip as "[label]"; `list[0]` and a whole `[[token]]` are no chips
_CHIP = re.compile(r"(?<![\w\[\]])\[([^\[\]\n]+)\](?!\])")


def _owner_device_only(req: Any) -> None:
    """Core let an owner's device in; anything else that gets here is refused too. An actor says
    "owner" by default, so only the device that core authenticated counts."""
    actor = req.actor
    if actor.agent is not None:
        raise Refused("inside_agent", "an agent cannot do this")
    if actor.surface != "web" or not actor.device or actor.role != "owner":
        raise Refused("owner_only", "this needs a signed-in device of the owner")


def _names(backend: Any) -> dict[str, str]:
    """What an agent is called aloud, by its short id."""
    if backend is None:
        return {}
    fleet = backend.fleet(all=True)
    groups = {g.id: g.name for g in fleet.groups}
    return {
        c.sid: redact.text(c.place or groups.get(c.group_id) or "").strip() or speakable.AN_AGENT
        for c in fleet.cards
    }


class Handlers:
    def __init__(self, api: Any, default_on: bool) -> None:
        self._api, self._default_on = api, default_on

    def state(self, req: Any) -> dict[str, bool]:
        _owner_device_only(req)
        return {"default_on": self._default_on}

    def speech(self, req: Any) -> dict[str, Any]:
        _owner_device_only(req)
        turn_id = req.params["turn"]
        words = req.arg("words", str(speakable.VOICE_WORDS))
        if words not in _WORDS:
            raise Refused("bad_request", "words is 60 or 200")
        if not _TURN.fullmatch(turn_id):
            raise NotFound("no such turn")
        threads = self._api.services.get("concierge.threads", ">=1,<2")
        (found,) = threads.turns(upto=turn_id, n=1)
        answer = _CHIP.sub(r"\1", found["answer"])
        names = _names(self._api.services.get("core.backend"))
        return speakable.speech(answer, names, voice=_WORDS[words])
