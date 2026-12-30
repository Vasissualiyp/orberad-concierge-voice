"""The spoken form of an answer: names, markup and tokens out, sentences and the word cap."""

from __future__ import annotations

import pytest

from orberad_concierge_voice import speakable

NAMES = {"c0ffe1": "demo-project"}


def say(text: str) -> str:
    return speakable.speakable(text, NAMES)


def test_code_is_not_read_out() -> None:
    told = say("Run this:\n```sh\nmake logs --all\n```\nThen look at the log.")
    assert told == "Run this: a code block, see the screen Then look at the log."
    # a block that never ends hides the rest, and a block of the page's own kind is one too
    assert say('Here it is. ```fleet-ui\n{"open": "graph"}') == (
        "Here it is. a code block, see the screen"
    )


@pytest.mark.parametrize(
    "written,told",
    [
        ("Ask @agent:c0ffe1 about it.", "Ask demo-project about it."),
        ("Ask @agent:0ddba1 about it.", "Ask an agent about it."),
        ("It moved to @group:docs.", "It moved to docs."),
        ('It moved to @group:"Log views" now.', "It moved to Log views now."),
        ("Wait for @job:box1/88 and @app:chart.", "Wait for a job and an application."),
        ("The log [[W12]] is drawn.", "The log is drawn."),
    ],
)
def test_references_become_names(written, told) -> None:
    assert say(written) == told


@pytest.mark.parametrize(
    "written,told",
    [
        ("Both c0ffe1 and 0ddba1 are idle.", "Both demo-project and are idle."),
        ("Waiting for: 0ddba1.", "Waiting for."),
        # numbers and words made of the same letters stay
        ("Row 204815 has a beaded border.", "Row 204815 has a beaded border."),
        ("Your feedback is on the defaced page.", "Your feedback is on the defaced page."),
        ("Saved as 9d0c4b7e21 just now.", "Saved as just now."),
        ("Run 5f0e6a1c-77aa-4b3d-9c21-0d9e8f7a6b5c ended.", "Run ended."),
    ],
)
def test_ids_are_not_spelled_out(written, told) -> None:
    assert say(written) == told


@pytest.mark.parametrize(
    "written,told",
    [
        ("Read https://docs.example.com/tests?page=2, then go on.", "Read, then go on."),
        ("Read [the guide](https://docs.example.com/tests).", "Read [the guide]."),
        ("Look into /srv/docs/api/chart.svg today.", "Look into chart.svg today."),
        ("Look into ~/docs/north today.", "Look into north today."),
        ("It wrote docs/north/index.html twice.", "It wrote index.html twice."),
        ("3/4 of the tests are done.", "3/4 of the tests are done."),
    ],
)
def test_addresses_go_and_paths_are_cut_to_their_name(written, told) -> None:
    assert say(written) == told


def test_markup_becomes_sentences() -> None:
    written = "## Today\n\n1. Draw the chart\n2. Name the tasks!\n\n__Then__ *rest* | `log_view`"
    assert say(written) == "Today Draw the chart. Name the tasks! Then rest log_view"


def test_a_secret_is_redacted_before_anything_else() -> None:
    secret = "sk-ant-" + "B" * 30
    for written in (f"It is {secret}.", f"`{secret}`", f"/srv/{secret}/log.svg", f"[{secret}](x)"):
        assert "B" * 8 not in say(written)


def test_sentences_end_at_their_marks_only() -> None:
    text = "Log v0.9 is up. It took 2.5 hours! Ask someone, i.e. the owner. Ready?"
    assert speakable.sentences(text) == [
        "Log v0.9 is up.",
        "It took 2.5 hours!",
        "Ask someone, i.e. the owner.",
        "Ready?",
    ]
    assert speakable.sentences(" \n ") == []


def test_an_endless_sentence_is_cut_where_it_breathes() -> None:
    text = ", ".join(f"test {n} of the northern run" for n in range(40)) + "."
    found = speakable.sentences(text)
    assert len(found) == 3 and all(len(piece) <= 400 for piece in found)
    assert all(piece.endswith(",") for piece in found[:-1])
    assert " ".join(found) == text


def test_the_cap_keeps_whole_sentences() -> None:
    chart, tasks = "Chart " * 35 + "ends.", "Tasks " * 30 + "end."
    assert speakable.cap([chart, tasks], 60) == ([chart, "More on screen."], True)
    assert speakable.cap([chart, tasks], 200) == ([chart, tasks], False)
    assert speakable.cap([], 60) == ([], False)


def test_a_first_sentence_over_the_cap_is_cut_at_a_word() -> None:
    kept, more = speakable.cap(["test " * 75 + "end."], 60)
    assert more is True
    assert kept == [("test " * 60).strip() + "…", "More on screen."]


def test_the_two_lengths_of_an_answer() -> None:
    answer = "The chart is drawn. " + "Every task has a name now. " * 20
    heard = speakable.speech(answer, NAMES, voice=True)
    assert heard["more"] is True and heard["sentences"][0] == "The chart is drawn."
    assert heard["words"] == 4 + 9 * 6 + len(["More", "on", "screen."])
    read = speakable.speech(answer, NAMES, voice=False)
    assert read["more"] is False and read["words"] == 4 + 20 * 6
