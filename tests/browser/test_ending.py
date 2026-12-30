"""The speech ends and the microphone is released in every way of leaving."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

SHORT = "The docs are done. The date picker is next. Nothing needs you."


def test_the_speech_ends_at_once(world) -> None:
    world.start().audio(20.0)
    world.script_text(SHORT)
    with world.page() as page:
        view = world.open(page)
        view.voice_on()

        def speaking(turns: int) -> None:
            view.hold("say something")
            view.finished(turns)
            expect(view.said).to_have_text("Speaking")
            view.sounds()

        speaking(1)
        world.hears("anything")
        view.mic.click()  # barge-in
        view.sounds(False)
        view.recording()
        view.mic.click()
        view.finished(2)
        view.sounds()
        view.mode.focus()
        page.keyboard.press("Escape")
        view.sounds(False)
        expect(view.said).to_have_text("")
        expect(view.mode).to_be_focused()  # Escape only ended the speech
        speaking(3)
        view.box.fill("a typed question")
        view.root.locator(".cc-send").click()  # a new question
        view.finished(4)
        view.sounds(False)
        speaking(5)
        page.evaluate(
            """() => {
              Object.defineProperty(document, 'hidden', {get: () => true, configurable: true});
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        view.sounds(False)
        page.evaluate("() => { delete document.hidden; }")


def test_closing_the_view_ends_the_sound(world) -> None:
    world.start(voice_mode=True).audio(20.0)
    world.script_text(SHORT)
    with world.page() as page:
        view = world.open(page)
        view.hold("say something")
        view.sounds()
        page.locator(".dock-tab[data-dock=concierge]").click()
        expect(page.locator(".cc-view")).to_have_count(0)
        view.sounds(False)
        before = len(world.spoken())
        page.wait_for_timeout(1000)
        assert len(world.spoken()) == before


def test_leaving_the_page_ends_the_sound_and_the_recording(world) -> None:
    world.start(voice_mode=True).audio(20.0)
    world.script_text(SHORT)
    # this listener comes after the page's own ones: it sees what they left
    kept = """() => window.addEventListener('pagehide', () =>
        sessionStorage.setItem('left', JSON.stringify([window.sounding.size, window.micOn()])))"""
    left = "() => JSON.parse(sessionStorage.getItem('left'))"
    with world.page() as page:
        view = world.open(page)
        view.hold("say something")
        view.sounds()
        page.evaluate(kept)
        page.reload()
        assert page.evaluate(left) == [0, False]
        view.mic.wait_for()
        view.mic.click()
        view.recording()
        assert view.mic_on()
        page.evaluate(kept)
        page.reload()
        assert page.evaluate(left) == [0, False]


def test_a_button_let_go_while_the_browser_asks_records_nothing(world) -> None:
    world.start(voice_mode=True)
    with world.page() as page:
        view = world.open(page)
        page.evaluate("() => (window.slowMic = true)")
        view.mic.hover()
        page.mouse.down()
        expect(view.mic).to_have_attribute("data-state", "asking")
        expect(view.said).to_have_text("")  # it does not listen yet
        page.wait_for_timeout(500)
        page.mouse.up()
        expect(view.said).to_have_text("The microphone was not ready: press again")
        page.evaluate("() => (window.slowMic = false)")
        page.wait_for_function("() => window.tracks.length === 1")
        page.wait_for_timeout(500)
        expect(view.mic).to_have_attribute("data-state", "idle")
        assert not view.mic_on()
        # a tap waits for the answer; a second tap gives up
        page.evaluate("() => (window.slowMic = true)")
        view.mic.click()
        expect(view.mic).to_have_attribute("data-state", "asking")
        view.mic.click()
        expect(view.mic).to_have_attribute("data-state", "idle")
        page.evaluate("() => (window.slowMic = false)")
        page.wait_for_function("() => window.tracks.length === 2")
        page.wait_for_timeout(300)
        assert not view.mic_on() and view.asked() == []


def test_a_press_the_browser_takes_away_sends_nothing(world) -> None:
    world.start(voice_mode=True)
    with world.page() as page:
        view = world.open(page)
        view.mic.hover()
        page.mouse.down()
        view.recording()
        # as a phone does for a call or a gesture of its own
        view.mic.evaluate(
            """(m) => { for (let id = 0; id < 9; id += 1)
              if (m.hasPointerCapture(id)) m.releasePointerCapture(id); }"""
        )
        expect(view.mic).to_have_attribute("data-state", "idle")
        assert not view.mic_on()
        page.mouse.up()
        page.wait_for_timeout(500)
        assert view.asked() == [] and view.box.input_value() == ""


def test_closing_the_view_while_it_records_releases_the_microphone(world) -> None:
    world.start(voice_mode=True)
    with world.page() as page:
        view = world.open(page)
        view.mic.click()
        view.recording()
        assert view.mic_on()
        page.locator(".dock-tab[data-dock=concierge]").click()
        expect(page.locator(".cc-view")).to_have_count(0)
        assert not view.mic_on()
        page.wait_for_timeout(500)
        assert view.asked() == []
