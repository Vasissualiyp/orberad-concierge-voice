"""One server, one speech server and the pages on them."""

from __future__ import annotations

import io
import json
import re
import sys
import time
import wave
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from actl_voice.testing import (
    STT_PATH,
    TTS_PATH,
    FakeSpeechServer,
    silence_wav,
    tone_wav,
)
from agentctl_core.auth.pairing import Pairing
from agentctl_core.kernel.paths import Paths
from agentctl_core.testing import browser
from agentctl_core.testing.web import ServerProcess, pair
from agentctl_core.web.cmd import new_pairing
from playwright.sync_api import expect, sync_playwright

import others
from conftest import REPO

SHOTS = Path(__file__).resolve().parent / "shots"
RATE = 48000


# what sounds now, kept by the page itself and, when it is left, for the next page of the tab;
# and a browser that takes its time to give the microphone, while `slowMic` is set
WATCH = """
window.sounding = new Set();
const play = AudioBufferSourceNode.prototype.start, end = AudioBufferSourceNode.prototype.stop;
AudioBufferSourceNode.prototype.start = function (...args) {
  window.sounding.add(this);
  this.addEventListener('ended', () => window.sounding.delete(this));
  return play.apply(this, args);
};
AudioBufferSourceNode.prototype.stop = function (...args) {
  window.sounding.delete(this);
  return end.apply(this, args);
};
window.tracks = [];
const devices = navigator.mediaDevices, open = devices.getUserMedia.bind(devices);
devices.getUserMedia = async (wanted) => {
  while (window.slowMic) await new Promise((done) => setTimeout(done, 20));
  const stream = await open(wanted);
  window.tracks.push(...stream.getTracks());
  return stream;
};
window.micOn = () => window.tracks.some((track) => track.readyState === 'live');
"""


def until(condition, seconds: float = 20.0):
    deadline = time.monotonic() + seconds
    while True:
        found = condition()
        if found:
            return found
        assert time.monotonic() < deadline, "it did not happen in time"
        time.sleep(0.05)


def _toml(lines: list[str], name: str, table: dict[str, Any]) -> None:
    """Tables of strings, numbers, booleans and lists; a dict value is a sub-table."""
    lines.append(f"[{name}]")
    subs = {}
    for key, value in table.items():
        if isinstance(value, dict):
            subs[key] = value
        else:
            lines.append(f"{key} = {json.dumps(value)}")
    for key, value in subs.items():
        _toml(lines, f"{name}.{key}", value)


def _microphone(path: Path) -> Path:
    """Half a second of quiet, then a tone that counts as speech, once for each capture."""
    with wave.open(str(path), "wb") as out:
        for index, part in enumerate((silence_wav(0.5, rate=RATE), tone_wav(30.0, rate=RATE))):
            with wave.open(io.BytesIO(part)) as source:
                if not index:
                    out.setparams(source.getparams())
                out.writeframes(source.readframes(source.getnframes()))
    return path


class World:
    """`start(...)` then `with world.page() as page:`."""

    def __init__(self, root: Path) -> None:
        self.root, self.home = root, root / "actl"
        self.script_file = root / "script.json"
        self.project = root / "demo-project"
        self.project.mkdir()
        self.speech = FakeSpeechServer()
        self.audio(8.0)
        self.server: Any = None
        self.owner: Any = None
        self.watches: list[Any] = []
        self.requests: list[tuple[str, str, Any]] = []

    # -- the servers -------------------------------------------------------------------------

    def start(
        self,
        *,
        stt: bool = True,
        tts: bool = True,
        voice_mode: bool | None = None,
    ) -> World:
        tree = others.tree("concierge")
        engine = [sys.executable, str(tree / "tests" / "fakeengine.py")]
        voice: dict[str, Any] = {}
        if stt:
            voice["stt_url"] = self.speech.url_stt
        if tts:
            voice["tts_url"] = self.speech.url_tts
        plugins: dict[str, Any] = {
            "paths": [str(tree), str(others.tree("voice")), str(REPO)],
            "concierge": {
                "models_on": True,
                "engine_order": ["claude"],
                "claude_command": engine,
                "timezone": "UTC",
                "env": {"CC_FAKE_SCRIPT": str(self.script_file)},
            },
            "voice": voice,
        }
        if voice_mode is not None:
            plugins["concierge-voice"] = {"default_on": voice_mode}
        lines: list[str] = []
        _toml(lines, "plugins", plugins)
        claude = [sys.executable, str(tree / "tests" / "fakeclaude.py")]
        _toml(lines, "harness.fake", {"work_s": 0.05})
        _toml(lines, "harness.claude", {"command": claude, "pretrust": False})
        config = self.home / "config" / "config.toml"
        config.parent.mkdir(parents=True, mode=0o700)
        config.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.script_text("A fine and complete answer.")
        env = {"ACTL_HOME": str(self.home), "ACTL_HOST_NAME": "box1"}
        self.server = ServerProcess(env=env)
        self.server.__enter__()
        self.owner = pair(self.server.url, self.server.pair_link)
        return self

    def close(self) -> None:
        if self.server is not None:
            self.server.__exit__(None, None, None)
            assert "Traceback" not in self.server.stderr, self.server.stderr
        self.speech.close()

    # -- what the engine and the speech servers answer ---------------------------------------

    def script(self, steps: list) -> None:
        self.script_file.write_text(json.dumps(steps), encoding="utf-8")

    def script_text(self, text: str) -> None:
        self.script([{"text": text}, {"result": "", "cost": 0.01}])

    def script_plan(self, title: str, ref: str, action: str = "send", params=None) -> None:
        text = {"text": "Please write down what is left to do."}
        args = {
            "action": action,
            "title": title,
            "selector": {"refs": [ref]},
            "params": text if params is None else params,
        }
        self.script(
            [
                {"tool": "propose_plan", "args": args},
                {"text": "I prepared a plan; nothing runs until you confirm it."},
                {"result": "", "cost": 0},
            ]
        )

    def hears(self, text: str) -> None:
        self.speech.reply(STT_PATH, body={"text": text})

    def audio(self, seconds: float) -> None:
        """How long each sentence of the fake speaker sounds."""
        self.speech.reply(TTS_PATH, body=tone_wav(seconds), content_type="audio/wav")

    def spoken(self) -> list[str]:
        return [r["json"]["input"] for r in self.speech.requests if r["path"] == TTS_PATH]

    # -- the fleet ---------------------------------------------------------------------------

    def state(self) -> dict:
        return self.owner.get("/api/x/concierge/state").json()

    def plan(self, plan_id: str) -> dict:
        return self.owner.get(f"/api/x/concierge/plans/{plan_id}").json()

    def agent(self, prompt: str, name: str) -> str:
        body = {"kind": "fake", "cwd": str(self.project), "prompt": prompt, "name": name}
        made = self.owner.post("/api/new", {"via": "click", **body})
        assert made.status == 200, made.body
        ref = made.json()["card"]["ref"]

        def idle():
            cards = self.owner.get("/api/fleet?all=1").json()["cards"]
            return any(c["ref"] == ref and c["state"] in ("done", "idle") for c in cards)

        until(idle)
        return ref

    def transcript(self, ref: str) -> str:
        page = self.owner.get(f"/api/agents/{ref}/transcript?limit=50").json()
        return "\n".join(t.get("text") or "" for t in page["turns"])

    def screen(self, ref: str) -> str:
        """The agent's terminal: what is typed shows here before the agent has read it."""
        answer = self.owner.get(f"/api/agents/{ref}/screen")
        assert answer.status == 200, answer.body
        return json.dumps(answer.json())

    # -- the pages ---------------------------------------------------------------------------

    @contextmanager
    def page(self, size=browser.DESKTOP, theme="light", role="owner", allow=()):
        heard = _microphone(self.root / "heard.wav")
        with sync_playwright() as p:
            chromium = p.chromium.launch(
                args=[
                    "--use-fake-ui-for-media-stream",
                    "--use-fake-device-for-media-stream",
                    f"--use-file-for-fake-audio-capture={heard}%noloop",
                    "--autoplay-policy=no-user-gesture-required",
                ]
            )
            try:
                context = chromium.new_context(**size, color_scheme=theme)
                context.set_default_timeout(15_000)
                context.grant_permissions(["microphone"], origin=self.server.url.rstrip("/"))
                context.add_init_script(WATCH)
                page = context.new_page()
                watch = browser.watch_console(page)
                for pattern in allow:
                    watch.allow(pattern)
                page.on(
                    "request",
                    lambda r: self.requests.append((r.method, r.url, r.post_data)),
                )
                pairing = Pairing(Paths.from_env({"ACTL_HOME": str(self.home)}))
                link = new_pairing(pairing, self.server.url.rstrip("/"), name="", role=role)
                browser.paired_page(self.server, page, link["link"])
                yield page
                browser.assert_clean(watch)
            finally:
                chromium.close()

    def open(self, page, phone: bool = False) -> View:
        if phone:
            page.goto(self.server.url.rstrip("/") + "/app/dock/concierge")
        else:
            page.locator(".dock-tab[data-dock=concierge]").click()
        root = page.locator(".cc-view")
        root.locator(".cc-ta").wait_for()
        root.locator(".cc-eng").filter(has_text=re.compile(r"\w")).wait_for()
        return View(self, page, root)

    def shot(self, page, name: str) -> None:
        SHOTS.mkdir(exist_ok=True)
        page.evaluate("() => document.fonts.ready")
        page.wait_for_timeout(300)
        page.screenshot(path=SHOTS / f"{name}.png")


class View:
    def __init__(self, world: World, page: Any, root: Any) -> None:
        self.world, self.page, self.root = world, page, root
        self.mic = root.locator(".cv-mic")
        self.mode = root.locator(".cv-mode")
        self.said = root.locator(".cv-said")
        self.box = root.locator(".cc-ta")
        self.turns = root.locator(".cc-turn")
        self.say = root.locator(".cv-say")

    def voice_on(self) -> None:
        expect(self.mode).to_be_visible()
        if self.mode.get_attribute("aria-pressed") != "true":
            self.mode.click()
        expect(self.mode).to_have_attribute("aria-pressed", "true")

    def recording(self, seconds: float = 1.3) -> None:
        expect(self.mic).to_have_attribute("data-state", "recording")
        self.page.wait_for_timeout(int(seconds * 1000))

    def hold(self, text: str, seconds: float = 1.3) -> None:
        """Push to talk: press, speak, let go."""
        self.world.hears(text)
        self.mic.hover()
        self.page.mouse.down()
        self.recording(seconds)
        self.page.mouse.up()

    def tap(self, text: str) -> None:
        self.world.hears(text)
        self.mic.click()
        self.recording()
        self.mic.click()

    def sounds(self, expected: bool = True) -> None:
        """Whether a sound is played now, as the browser's audio sees it."""
        found = "(want) => (window.sounding.size > 0) === want"
        self.page.wait_for_function(found, arg=expected)

    def said_aloud(self, sentence: str) -> None:
        until(lambda: sentence in self.world.spoken())

    def mic_on(self) -> bool:
        return self.page.evaluate("() => window.micOn()")

    def finished(self, turns: int) -> None:
        expect(self.turns).to_have_count(turns)
        expect(self.root.locator(".cc-turn.running")).to_have_count(0)

    def asked(self) -> list[dict]:
        return [
            json.loads(body)
            for method, url, body in self.world.requests
            if method == "POST" and url.endswith("/api/x/concierge/ask")
        ]
