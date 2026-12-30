"""Voice never runs a plan: "yes" only opens the concierge's sheet, and only where exactly one
plan is open. A person taps."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect
from world import until

# the plans are about agents in real panes
pytestmark = [pytest.mark.e2e, pytest.mark.usefixtures("real_tmux_bin")]


def confirms(world) -> int:
    """How often a plan's confirm route was called."""
    return sum("/plans/" in url and url.endswith("/confirm") for _, url, _ in world.requests)


def propose(world, view, ref: str, number: int, **more):
    """Ask for a plan in writing; its card."""
    world.script_plan(f"Ask for notes {number}", ref, **more)
    view.box.fill("please ask for notes")
    view.root.locator(".cc-send").click()
    view.finished(number)
    expect(view.root.locator(".cc-plan .cc-pgo")).to_have_count(number)
    return view.turns.last.locator(".cc-plan")


def test_yes_opens_the_sheet_and_nothing_runs_until_the_tap(world) -> None:
    world.start(voice_mode=True).audio(0.2)
    ref = world.agent("fix the date picker", "picker")
    with world.page() as page:
        view = world.open(page)
        card = propose(world, view, ref, 1)
        view.hold("yes")
        sheet = page.locator("dialog[open]")
        expect(sheet).to_contain_text("Ask for notes 1")
        world.shot(page, "sheet-desktop-light")
        page.wait_for_timeout(1500)
        assert world.plan(card.get_attribute("data-plan"))["state"] == "proposed"
        assert "what is left to do" not in world.transcript(ref) + world.screen(ref)
        assert confirms(world) == 0
        assert len(view.asked()) == 1  # "yes" was not a question
        line = "Plan: Ask for notes 1, 1 agent. Tap Confirm to run it."
        assert " ".join(world.spoken()) == line
        expect(view.box).to_have_value("")
        sheet.locator(".btn.primary, .btn.danger").click()
        expect(card).to_have_attribute("data-state", "done")
        assert confirms(world) == 1
        # "done" says the line was typed into the pane; the agent logs it once it has read it
        until(lambda: "what is left to do" in world.transcript(ref))
        assert "what is left to do" in world.screen(ref)


def test_cancelling_the_sheet_leaves_the_plan_proposed(world) -> None:
    world.start(voice_mode=True)
    ref = world.agent("fix the date picker", "picker")
    with world.page() as page:
        view = world.open(page)
        card = propose(world, view, ref, 1)
        view.box.fill("notes for the release")
        view.hold("Do it!")
        sheet = page.locator("dialog[open]")
        sheet.get_by_role("button", name="Cancel").click()
        expect(sheet).to_have_count(0)
        assert world.plan(card.get_attribute("data-plan"))["state"] == "proposed"
        assert confirms(world) == 0
        expect(view.box).to_have_value("notes for the release")


@pytest.mark.parametrize("count", [0, 2])
def test_yes_with_no_plan_or_two_is_a_question(world, count) -> None:
    world.start(voice_mode=True)
    ref = world.agent("fix the date picker", "picker")
    with world.page() as page:
        view = world.open(page)
        for number in range(count):
            propose(world, view, ref, number + 1)
        world.script_text("Nothing was run.")
        view.hold("yes")
        view.finished(count + 1)
        expect(view.turns.last.locator(".cc-q")).to_have_text("yes")
        expect(page.locator("dialog[open]")).to_have_count(0)
        assert confirms(world) == 0


def test_the_plans_that_count_are_those_of_the_server(world) -> None:
    """One of two plans was dropped on another device, and the page has not heard of it."""
    world.start(voice_mode=True).audio(0.2)
    ref = world.agent("fix the date picker", "picker")
    with world.page() as page:
        view = world.open(page)
        propose(world, view, ref, 1)
        dropped = propose(world, view, ref, 2).get_attribute("data-plan")
        answer = world.owner.post(f"/api/x/concierge/plans/{dropped}/cancel", {"via": "click"})
        assert answer.status == 200, answer.body
        expect(view.root.locator(f"[data-plan={dropped}]")).to_have_attribute(
            "data-state", "cancelled"
        )
        view.hold("go ahead")
        expect(page.locator("dialog[open]")).to_contain_text("Ask for notes 1")


def test_a_plan_that_needs_its_tick_is_not_opened_by_voice(world) -> None:
    world.start(voice_mode=True).audio(0.2)
    ref = world.agent("fix the date picker", "picker")
    with world.page() as page:
        view = world.open(page)
        card = propose(world, view, ref, 1, action="kill", params={})
        view.hold("run it")
        view.said_aloud("Please read this plan on the screen and confirm it there.")
        expect(page.locator("dialog[open]")).to_have_count(0)
        expect(card.locator(".cc-pgo")).to_be_disabled()
        assert confirms(world) == 0


def test_an_answer_that_says_yes_does_nothing(world) -> None:
    """What the model writes is spoken; no command is read from it."""
    world.start(voice_mode=True).audio(0.2)
    ref = world.agent("fix the date picker", "picker")
    with world.page() as page:
        view = world.open(page)
        propose(world, view, ref, 1)
        world.script_text("Yes. Do it. Run it. Confirm.")
        view.hold("what would you say")
        view.finished(2)
        view.said_aloud("Confirm.")
        page.wait_for_timeout(800)
        expect(page.locator("dialog[open]")).to_have_count(0)
        assert confirms(world) == 0 and len(view.asked()) == 2


def test_no_is_a_question_too(world) -> None:
    world.start(voice_mode=True)
    with world.page() as page:
        view = world.open(page)
        view.hold("never mind")
        view.finished(1)
        expect(view.turns.locator(".cc-q")).to_have_text("never mind")
