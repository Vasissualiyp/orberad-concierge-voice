"""Asking by voice, hearing the answer and ending the speech."""

from __future__ import annotations

import re

import pytest
from agentctl_core.testing import browser
from playwright.sync_api import expect
from world import View, until

pytestmark = pytest.mark.e2e

# the button's fill is the accent colour
FILLED = """b => {
  const probe = document.body.appendChild(document.createElement('i'));
  probe.style.color = 'var(--accent)';
  const accent = getComputedStyle(probe).color;
  probe.remove();
  return getComputedStyle(b).backgroundColor === accent;
}"""

LONG = "The date picker is ready. " + " ".join(
    f"Point {n} of the plan is about the docs and their examples." for n in range(1, 9)
)
SHORT = "The docs are done. The date picker is next. Nothing needs you."


def test_hold_asks_by_voice_and_the_answer_is_spoken_in_order(world) -> None:
    world.start().audio(0.3)
    world.script_text(LONG)
    with world.page() as page:
        view = world.open(page)
        view.voice_on()
        view.hold("how is the date picker")
        view.finished(1)
        expect(view.turns.locator(".cc-q")).to_have_text("how is the date picker")
        (body,) = view.asked()
        assert body["spoken"] is True and body["via"] == "click"
        turn = world.state()["thread"]["turns"][0]["id"]
        want = world.owner.get(f"/api/x/concierge-voice/speech/{turn}").json()
        said = want["sentences"]
        assert said[-1] == "More on screen." and len(" ".join(said[:-1]).split()) <= 60
        until(lambda: len(world.spoken()) == len(said))
        got = world.spoken()
        assert sorted(got) == sorted(said)
        # the speaker fetches a few ahead, never further: each comes after those before the window
        for index, sentence in enumerate(said):
            assert set(said[: max(0, index - 3)]) <= set(got[: got.index(sentence)])
        # the whole answer stays on screen
        expect(view.turns.locator(".cc-seg")).to_contain_text("Point 8 of the plan")
        expect(view.box).to_have_value("")


def test_tap_and_keyboard_ask_too(world) -> None:
    world.start(voice_mode=True)
    with world.page() as page:
        view = world.open(page)
        expect(view.mode).to_have_attribute("aria-pressed", "true")  # the server's default
        view.tap("who works on the docs")
        view.finished(1)
        world.hears("who works on the date picker")
        view.mic.focus()
        page.keyboard.press("Space")
        view.recording()
        page.keyboard.press("Space")
        view.finished(2)
        first, second = view.asked()
        assert first["via"] == "click" and second["via"] == "key"
        expect(view.box).not_to_be_focused()


def test_voice_mode_off_dictates_at_the_caret_and_sends_nothing(world) -> None:
    world.start()
    with world.page() as page:
        view = world.open(page)
        expect(view.mode).to_have_attribute("aria-pressed", "false")
        view.box.fill("please  now")
        view.box.evaluate("b => b.setSelectionRange(7, 7)")
        view.tap("look at the docs")
        expect(view.box).to_have_value("please look at the docs now")
        assert view.asked() == [] and world.spoken() == []
        assert view.turns.count() == 0
        world.shot(page, "dictated-desktop-light")


def test_the_choice_of_voice_mode_is_remembered(world) -> None:
    world.start()
    with world.page() as page:
        view = world.open(page)
        view.voice_on()
        page.reload()
        view = world.open(page) if page.locator(".cc-view").count() == 0 else view
        expect(view.mode).to_have_attribute("aria-pressed", "true")


def test_a_draft_stays_and_words_that_were_not_sent_are_kept(world) -> None:
    world.start(voice_mode=True).audio(0.2)
    world.script_text(SHORT)
    with world.page() as page:
        view = world.open(page)
        view.box.fill("notes for the release")
        view.hold("how are the docs")
        view.finished(1)
        expect(view.turns.locator(".cc-q")).to_have_text("how are the docs")
        expect(view.box).to_have_value("notes for the release")
        world.script([{"sleep": 30}, {"result": "", "cost": 0}])
        view.box.fill("something slow")
        view.root.locator(".cc-send").click()
        expect(view.root.locator(".cc-turn.running")).to_have_count(1)
        view.box.fill("notes for the release")
        view.hold("and the date picker")  # one question at a time
        expect(view.said).to_have_text("Not sent: your words are in the box")
        expect(view.box).to_have_value("notes for the release and the date picker")
        assert len(view.asked()) == 2
        view.hold("Quiet.")
        view.finished(2)
        expect(view.turns.last.locator(".cc-stopped")).to_be_visible()
        expect(view.box).to_have_value("notes for the release and the date picker")


def test_a_second_view_neither_asks_nor_speaks_a_second_time(world) -> None:
    """The dock and a workspace pane in one window, and a second window of the same browser."""
    world.start(voice_mode=True).audio(0.3)
    world.script([{"sleep": 1.0}, {"text": SHORT}, {"result": "", "cost": 0}])
    with world.page() as page:
        other = page.context.new_page()
        other.goto(page.url)
        there = world.open(other)
        page.bring_to_front()
        view = world.open(page)
        # a second view of the same window: what a workspace pane makes
        page.evaluate(
            """async () => {
              const { points, sdkFor } = await import('@actl/sdk');
              const sdk = sdkFor('concierge');
              const panel = points.items('core.panels').find((p) => p.type === 'concierge');
              const host = document.body.appendChild(document.createElement('div'));
              host.id = 'second';
              (await panel.load())(host, {}, { sdk, id: 'second', setState() {}, close() {} });
            }"""
        )
        expect(page.locator("#second .cv-mic")).to_be_visible()
        first = View(world, page, page.locator(".dock .cc-view"))
        first.hold("how are the docs")
        first.finished(1)
        there.finished(1)
        expect(page.locator("#second .cc-turn")).to_have_count(1)
        until(lambda: len(world.spoken()) == 3)
        page.wait_for_timeout(2500)
        assert len(world.spoken()) == 3
        assert len(view.asked()) == 1
        assert len(world.state()["thread"]["turns"]) == 1


def test_repeat_and_stop(world) -> None:
    world.start().audio(0.2)
    world.script_text(SHORT)
    with world.page() as page:
        view = world.open(page)
        view.voice_on()
        view.hold("how are the docs")
        view.finished(1)
        until(lambda: len(world.spoken()) == 3)
        expect(view.said).to_have_text("")
        first = sorted(world.spoken())
        view.hold("say that again")
        until(lambda: len(world.spoken()) == 6)
        assert sorted(world.spoken()[3:]) == first
        assert len(view.asked()) == 1
        # a running turn is stopped too
        world.script([{"sleep": 30}, {"result": "", "cost": 0}])
        view.box.fill("something slow")
        view.root.locator(".cc-send").click()
        expect(view.root.locator(".cc-turn.running")).to_have_count(1)
        view.hold("stop")
        view.finished(2)
        expect(view.turns.last.locator(".cc-stopped")).to_be_visible()
        assert len(view.asked()) == 2  # "stop" was not asked


def test_the_speaker_button_reads_an_answer_and_stops(world) -> None:
    world.start().audio(20.0)
    world.script_text(LONG)
    with world.page() as page:
        view = world.open(page)
        view.box.fill("how is the date picker")
        view.root.locator(".cc-send").click()
        view.finished(1)
        assert world.spoken() == []  # typed: nothing is read by itself
        expect(view.say).to_have_attribute("aria-pressed", "false")
        view.say.click()
        expect(view.say).to_have_attribute("aria-pressed", "true")
        until(lambda: len(world.spoken()) >= 1)
        expect(view.say).to_have_attribute("title", "Stop")
        world.shot(page, "reading-desktop-light")
        view.say.click()
        expect(view.say).to_have_attribute("aria-pressed", "false")
        turn = world.state()["thread"]["turns"][0]["id"]
        read = world.owner.get(f"/api/x/concierge-voice/speech/{turn}?words=200").json()
        assert read["words"] > 60 and read["more"] is False


def test_speech_output_down_greys_the_buttons_and_text_keeps_working(world) -> None:
    world.start()
    world.speech.reply("/v1/audio/speech", status=503)
    world.script_text(SHORT)
    with world.page(allow=("Failed to load resource",)) as page:
        view = world.open(page)
        view.voice_on()
        view.hold("how are the docs")
        view.finished(1)
        toast = page.locator(".toast", has_text="Speech offline, text only")
        expect(toast).to_have_count(1)
        expect(view.mode).to_have_attribute("title", "Speech offline, text only")
        expect(view.say).to_have_attribute("aria-disabled", "true")
        world.shot(page, "offline-desktop-light")
        view.box.fill("and in writing")
        view.root.locator(".cc-send").click()
        view.finished(2)
        view.hold("and by voice")
        view.finished(3)
        expect(toast).to_have_count(0)  # told once: the first one has faded, none came again


def test_without_speech_output_there_is_only_dictation(world) -> None:
    world.start(tts=False, voice_mode=True)
    with world.page() as page:
        view = world.open(page)
        expect(view.mic).to_be_visible()
        expect(view.mode).to_be_hidden()
        view.tap("note this")
        expect(view.box).to_have_value("note this")
        assert view.asked() == []
        view.root.locator(".cc-send").click()
        view.finished(1)
        expect(view.say).to_be_hidden()
        assert world.spoken() == []


def test_without_speech_input_nothing_is_shown(world) -> None:
    world.start(stt=False)
    with world.page() as page:
        view = world.open(page)
        view.box.fill("hello")
        view.root.locator(".cc-send").click()
        view.finished(1)
        expect(view.mic).to_be_hidden()
        expect(view.mode).to_be_hidden()
        expect(view.say).to_be_hidden()


def test_a_viewer_sees_nothing_of_it(world) -> None:
    world.start(voice_mode=True)
    with world.page(role="viewer", allow=("Failed to load resource",)) as page:
        page.locator(".dock-tab[data-dock=concierge]").click()
        expect(page.locator(".cc-view")).to_contain_text("Only the owner can use the concierge.")
        expect(page.locator(".cv")).to_be_hidden()
        assert world.spoken() == []


@pytest.mark.usefixtures("real_tmux_bin")
def test_in_a_promoted_concierge_the_words_go_into_the_box(world) -> None:
    world.start(voice_mode=True)
    made = world.owner.post("/api/x/concierge/promote", {"via": "click"})
    assert made.status == 200, made.body
    with world.page() as page:
        view = world.open(page)
        expect(view.box).to_be_disabled()
        view.hold("tell the docs agent to go on")
        expect(view.box).to_have_value("tell the docs agent to go on")
        page.wait_for_timeout(800)
        assert view.turns.count() == 0 and world.state()["thread"]["turns"] == []
        assert view.asked() == []


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("name,size", [("desktop", browser.DESKTOP), ("phone", browser.PHONE)])
def test_pictures_and_targets(world, name, size, theme) -> None:
    phone = name == "phone"
    world.start(voice_mode=True).audio(20.0)
    world.script_text(SHORT)
    with world.page(size, theme) as page:
        view = world.open(page, phone)
        expect(view.mic).to_be_visible()
        world.shot(page, f"ready-{name}-{theme}")
        if phone:
            for part in (view.mic, view.mode):
                box = part.bounding_box()
                assert box["width"] >= 44 and box["height"] >= 44, box
            assert view.mic.evaluate("m => getComputedStyle(m).userSelect") == "none"
            assert not view.mic.evaluate(
                "m => m.dispatchEvent(new MouseEvent('contextmenu', {cancelable: true}))"
            )
        world.hears("how are the docs")
        view.mic.hover()
        page.mouse.down()
        view.recording()
        expect(view.said).to_have_text("Listening")
        expect(view.root.locator(".cv-time")).to_have_text(re.compile(r"0:0\d"))
        # held under the pointer, it still looks like it records
        assert view.mic.evaluate(FILLED), "the recording button has no accent fill"
        world.shot(page, f"listening-{name}-{theme}")
        page.mouse.up()
        view.finished(1)
        expect(view.said).to_have_text("Speaking")
        if phone:
            expect(view.box).not_to_be_focused()  # the keyboard would open
            box = view.say.bounding_box()
            assert box["width"] >= 44 and box["height"] >= 44, box
        view.say.scroll_into_view_if_needed()
        world.shot(page, f"speaking-{name}-{theme}")
