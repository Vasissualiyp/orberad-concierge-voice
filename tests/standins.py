"""Stand-ins for the concierge and voice plugins, for the tests of the routes: what this plugin
asks of the server is `concierge.threads` alone."""

from __future__ import annotations

from types import SimpleNamespace

from agentctl_core.kernel.errors import NotFound
from agentctl_core.testing.web import StubBackend

SECRET = "sk-ant-" + "B" * 30
ANSWERS = {
    "ct-0000000001": "The build logs are with [demo-project]. " + "Every task has a name. " * 14,
    "ct-0000000002": f"It was {SECRET}, from https://docs.example.com/keys. That is all.",
    "ct-0000000003": "",
    "ct-0000000004": "Take rows[2] and [the guide](https://docs.example.com/a), not [[W12]]. "
    "Ask c0ffe1, c0ffe2 or c0ffe3.",
}


class Threads:
    def __init__(self) -> None:
        self.calls: list = []

    def turns(self, thread=None, *, upto=None, n=6):
        self.calls.append((upto, n))
        if upto not in ANSWERS:
            raise NotFound(f"no turn {upto}")
        return [{"id": upto, "answer": ANSWERS[upto], "state": "done"}]


class Plugin:
    def __init__(self, name: str, threads: Threads | None = None) -> None:
        self.id = self.owner = name
        self.requires: tuple = ()
        self._threads = threads

    def register(self, api) -> None:
        if self._threads is not None:
            api.services.provide("concierge.threads", self._threads, version="1.0")


def _card(sid: str, place: str, group: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(sid=sid, place=place, group_id=group)


class Backend(StubBackend):
    def fleet(self, *, all: bool = False):
        cards = (_card("c0ffe1", "log-viewer"), _card("c0ffe2", "", "g1"), _card("c0ffe3", ""))
        return SimpleNamespace(cards=cards, groups=(SimpleNamespace(id="g1", name="docs"),))


concierge = Plugin("concierge", Threads())
voice = Plugin("voice")
