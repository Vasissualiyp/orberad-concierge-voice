"""Voice never confirms, never sends to an agent and never calls a plan route: no code here names
one, imports the other plugins, trusts what a record says about itself or keeps anything about
speech."""

from __future__ import annotations

import ast
import re

import pytest

from conftest import REPO

SRC = REPO / "src" / "orberad_concierge_voice"
PYTHON = {p.name: p.read_text(encoding="utf-8") for p in sorted(SRC.rglob("*.py"))}
SCRIPT = {p.name: p.read_text(encoding="utf-8") for p in sorted(SRC.rglob("*.js"))}

NOT_IN_CODE = {
    "a plan route or a way to an agent": (
        r"plans?/|/confirm\b|/send\b|/ask\b|/api/x/concierge/|/api/agents|\bhandoff\b"
    ),
    "a request that changes something": (
        r"api\.(post|raw|put|delete)\b|\bfetch\(|XMLHttp|sendBeacon"
    ),
    "a press nobody made": r"\.click\(\)|requestSubmit|dispatchEvent|new (Keyboard|Mouse|Pointer)",
    "markup from text": r"innerHTML|outerHTML|insertAdjacentHTML|\beval\(",
    # an agent can write these into its own record: they say nothing about a person
    "a record's word for a person": r"\bspawned_by\b|\borigin\b|\brefs\b",
}


@pytest.mark.parametrize("what", NOT_IN_CODE)
def test_no_code_holds(what) -> None:
    found = [n for n, text in {**PYTHON, **SCRIPT}.items() if re.search(NOT_IN_CODE[what], text)]
    assert found == []


def uses(name: str) -> list[str]:
    """Where a method of a service is called, by file."""
    return [n for n, text in SCRIPT.items() for _ in re.findall(rf"\.{name}\(", text)]


def test_the_concierge_is_used_through_these_calls_only() -> None:
    called = set(re.findall(r"concierge\(\)\.(\w+)", SCRIPT["speech.js"]))
    assert called == {"stop", "promoted", "openPlans", "openConfirm"}
    assert uses("openConfirm") == ["speech.js"]
    # one place sends, with the press that ended the recording
    assert uses("submit") == ["composer.js"]
    assert "ctx.submit(via, { spoken: true })" in SCRIPT["composer.js"]


def test_the_other_plugins_are_not_imported() -> None:
    for name, text in PYTHON.items():
        modules = set()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                modules |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                modules.add(node.module or "")
        assert not {
            m for m in modules if m.split(".")[0] in ("orberad_concierge", "orberad_voice")
        }, name


def test_nothing_is_stored_or_logged() -> None:
    for name, text in PYTHON.items():
        assert not re.search(
            r"\.store\(|log\.get|\blogging\b|\bprint\(|\bopen\(|write_text", text
        ), name
    # the browser keeps the choice of voice mode and nothing else
    kept = [n for n, text in SCRIPT.items() if re.search(r"\.setItem\(|indexedDB|sessionSt", text)]
    assert kept == ["mode.js"]
    assert SCRIPT["mode.js"].count(".setItem(") == 1
