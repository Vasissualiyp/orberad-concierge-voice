"""The two routes over core's server, with stand-ins for the concierge and voice plugins."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from agentctl_core.kernel.errors import Refused
from agentctl_core.model.types import Actor
from agentctl_core.testing.web import HttpSession, InProcessServer

from actl_concierge_voice import contributor, routes
from standins import SECRET, Backend, Plugin, Threads

BASE = "/api/x/concierge-voice"
PATHS = (f"{BASE}/speech/ct-0000000001", f"{BASE}/state")


def serve(**settings):
    threads = Threads()
    made = InProcessServer(
        [Plugin("concierge", threads), Plugin("voice"), contributor],
        backend=Backend(),
        settings={"plugins": {"concierge-voice": settings}} if settings else {},
    )
    return made, threads


@pytest.fixture
def server():
    made, threads = serve()
    with made as running:
        running.threads = threads
        yield running


def test_the_owner_gets_sentences_of_at_most_60_words(server) -> None:
    owner = server.session()
    reply = owner.get(f"{BASE}/speech/ct-0000000001")
    assert reply.status == 200, reply.body
    found = reply.json()
    assert found["more"] is True and found["sentences"][-1] == "More on screen."
    # the name of a chip is spoken without its brackets
    assert found["sentences"][0] == "The build logs are with demo-project."
    assert len(" ".join(found["sentences"][:-1]).split()) <= 60
    read = owner.get(f"{BASE}/speech/ct-0000000001?words=200").json()
    assert read["more"] is False and read["words"] > 60
    assert server.threads.calls == [("ct-0000000001", 1)] * 2


def test_secrets_and_links_are_not_spoken(server) -> None:
    found = server.session().get(f"{BASE}/speech/ct-0000000002").json()
    said = " ".join(found["sentences"])
    assert SECRET not in said and "B" * 8 not in said and "example.com" not in said
    assert found["sentences"][-1] == "That is all."


def test_brackets_that_are_no_chip_and_names_of_agents(server) -> None:
    found = server.session().get(f"{BASE}/speech/ct-0000000004").json()
    assert found["sentences"] == [
        "Take rows[2] and the guide, not.",
        "Ask log-viewer, docs or an agent.",
    ]


def test_an_answer_without_words_has_no_sentences(server) -> None:
    found = server.session().get(f"{BASE}/speech/ct-0000000003").json()
    assert found == {"sentences": [], "words": 0, "more": False}


def test_unknown_turn_and_bad_words(server) -> None:
    owner = server.session()
    for turn in ("ct-ffffffffff", "not%20a%20turn", "..%2f..%2fstate", "a" * 65):
        assert owner.get(f"{BASE}/speech/{turn}").status == 404, turn
    for words in ("61", "1000", "", "x"):
        reply = owner.get(f"{BASE}/speech/ct-0000000001?words={words}")
        assert reply.status == 400, words
    assert server.threads.calls == [("ct-ffffffffff", 1)]


def test_a_viewer_and_an_unknown_caller_are_refused(server) -> None:
    viewer = server.session(role="viewer")
    unknown = HttpSession(server.url)
    # what a caller says about itself is no session
    owner_cookie = server.session().cookie.partition("=")[0]
    claims = (
        {},
        {"x-actl-via": "click", "x-actl-agent": "box1/claude-1", "x-actl-role": "owner"},
        {"authorization": "Bearer " + "0" * 64},
        {"cookie": f"{owner_cookie}={'0' * 64}"},
    )
    for path in PATHS:
        assert viewer.get(path).status == 403, path
        assert viewer.get(path, {"x-actl-role": "owner"}).status == 403, path
        for claim in claims:
            assert unknown.raw("GET", path, headers=claim).status == 401, (path, claim)
    assert server.threads.calls == []


@pytest.mark.parametrize(
    "actor",
    [
        Actor("mcp", agent="box1/claude-1"),
        Actor("mcp", agent="unknown"),
        Actor("web", human=True, via="click", device="d-1", agent="box1/claude-1"),
        Actor("cli", human=True),
        Actor("cli", human=True, device="d-1"),
        Actor("web"),  # nobody was authenticated, though it says "owner" by default
        Actor("web", human=True, via="click"),
        Actor("web", human=True, via="click", device="d-1", role="viewer"),
        Actor("plugin:other", device="d-1"),
    ],
    ids=str,
)
def test_only_an_authenticated_device_of_the_owner_passes(actor) -> None:
    """Behind core's own check: an actor made in any other way gets nothing."""
    handlers = routes.Handlers(SimpleNamespace(), True)
    for handler in (handlers.speech, handlers.state):
        with pytest.raises(Refused) as refused:
            handler(SimpleNamespace(actor=actor))
        assert refused.value.code == ("inside_agent" if actor.agent else "owner_only")


def test_voice_mode_starts_off_unless_the_setting_says_so() -> None:
    for settings, expected in (({}, False), ({"default_on": True}, True)):
        made, _ = serve(**settings)
        with made as server:
            assert server.session().get(f"{BASE}/state").json() == {"default_on": expected}
