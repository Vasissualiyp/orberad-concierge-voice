"""The other two plugins, for the tests that need them: where their trees are.

A tree is found from ``ORBERAD_CONCIERGE`` / ``ORBERAD_VOICE`` (the directory with its
plugin.toml), else from the installed package when that is an editable install of such a tree."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

NAMES = {"concierge": "orberad_concierge", "voice": "orberad_voice"}
# read now: each test's isolation takes ORBERAD_* out of the environment
GIVEN = {name: os.environ.get(f"ORBERAD_{name.upper()}") for name in NAMES}


def tree(plugin: str) -> Path | None:
    module, variable = NAMES[plugin], f"ORBERAD_{plugin.upper()}"
    given = GIVEN[plugin]
    if given:
        found = Path(given).resolve()
        if not (found / "src" / module).is_dir() or not (found / "plugin.toml").is_file():
            raise RuntimeError(f"{variable} is not a tree of the plugin {plugin}: {found}")
        return found
    spec = importlib.util.find_spec(module)
    if spec is None or spec.origin is None:
        return None
    root = Path(spec.origin).resolve().parents[2]
    return root if (root / "plugin.toml").is_file() else None


def missing(*plugins: str) -> str:
    """Why the tests cannot run, or "" when every tree is there."""
    lacking = [p for p in plugins if tree(p) is None]
    if not lacking:
        return ""
    how = " and ".join(f"ORBERAD_{p.upper()}=/path/to/orberad-{p}" for p in lacking)
    return f"needs the plugin(s) {', '.join(lacking)}: set {how}, or install them editable"
