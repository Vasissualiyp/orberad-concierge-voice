# orberad-concierge-voice

<img src="docs/orberad.svg" align="right" width="72" alt="The logo of Orberad">

A plugin for [Orberad](https://github.com/Vasissualiyp/orberad): talk to the
[concierge](https://github.com/Vasissualiyp/orberad-concierge) and hear its answers.

![After saying "yes" to a plan: the confirmation sheet, with Cancel and Send, beside the concierge](docs/screenshots/confirm-sheet.png)

## What it does

Beside the concierge's box there is a microphone and a **Voice mode** button.

- **Voice mode off:** the microphone dictates into the box at the caret. Nothing is sent.
- **Voice mode on:** push to talk. Hold and let go, or tap to start and tap to stop. What you said appears in the box
  and is asked; a draft that stood there comes back. The answer is spoken as soon as it is ready: at most 60 words, cut
  at a sentence, then "More on screen." Only the page where you asked speaks.
- Every finished answer has a speaker button: press to hear it (at most 200 words), press again to stop.
- Pressing the microphone, Escape in the concierge, closing it, hiding the tab or asking something new stops the speech.
- There is no wake word and no microphone that stays on.

**Voice never confirms a plan.** "Yes" only opens the confirmation sheet and says which plan it is and how many agents
take part; the plan runs when a person taps the button there.

<p>
  <img src="docs/screenshots/speaking.png" width="40%" alt="An answer being spoken: speaker button, microphone and Voice mode">
  <img src="docs/screenshots/phone-listening.png" width="24%" alt="Listening on a phone">
</p>

The pictures show made-up data, a stand-in speech server and a stand-in microphone.

## What you need

- Orberad 1.13 or newer (below 2).
- The plugin [concierge](https://github.com/Vasissualiyp/orberad-concierge), 0.2 or newer (required).
- The plugin [voice](https://github.com/Vasissualiyp/orberad-voice), 0.1 or newer (required), with a speech-to-text server
  or provider. Voice mode and the speaker buttons also need text-to-speech. Without speech to text nothing is shown.
- A browser with a microphone, which means HTTPS or `localhost`.

## Install

1. Install [Orberad](https://github.com/Vasissualiyp/orberad).
2. Add the three plugins, the needed ones first:

   ```sh
   orberad plugin add https://github.com/Vasissualiyp/orberad-concierge
   orberad plugin add https://github.com/Vasissualiyp/orberad-voice
   orberad plugin add https://github.com/Vasissualiyp/orberad-concierge-voice
   ```

3. Set up speech in `~/.config/orberad/config.toml`. For two servers on your own machine (how to start them:
   [orberad-voice](https://github.com/Vasissualiyp/orberad-voice)):

   ```toml
   [plugins.voice]
   stt_url = "http://127.0.0.1:8178/v1/audio/transcriptions"
   tts_url = "http://127.0.0.1:8880/v1/audio/speech"
   tts_model = "kokoro"
   tts_voice = "af_heart"

   # optional: answers by a model; plans (the "yes" below) need it
   [plugins.concierge]
   models_on = true
   ```

4. Restart the web server with `orberad web restart`.
5. Open the web page and press `c`. A microphone and **Voice mode** stand under the box.

**From a checkout** instead of `orberad plugin add`, name the directories in `config.toml`, then restart:

```toml
[plugins]
paths = ["/home/alice/src/orberad-concierge", "/home/alice/src/orberad-voice", "/home/alice/src/orberad-concierge-voice"]
```

**Update, switch off, remove:**

```sh
orberad plugin update concierge-voice
orberad plugin disable concierge-voice       # and: orberad plugin enable concierge-voice
orberad plugin remove concierge-voice        # keeps its settings and state; --purge deletes them
orberad web restart                # after any of these
```

A directory named in `paths` cannot be removed with `remove`: take it out of the file. See
[Plugins](https://github.com/Vasissualiyp/orberad/blob/main/docs/plugins.md).

## Use it

1. Press **Voice mode**.
2. Hold the microphone, ask "who needs me right now?", and let go.
3. The question appears in the box, is sent, and the answer is read aloud.
4. If the concierge proposes a plan (this needs model use, step 3 of Install), say "yes" to open its sheet, then tap the button.

Some whole utterances are not questions:

| You say                                          | What happens                                             |
| ------------------------------------------------ | -------------------------------------------------------- |
| stop, quiet, be quiet, shut up, enough           | the speech stops, and a running answer is stopped        |
| repeat, say that again, again                    | the last answer is spoken again                          |
| yes, yeah, yep, confirm, do it, go ahead, run it | with exactly one open plan: its confirmation sheet opens |

While the sheet is open the page behind it, the microphone included, cannot be pressed: close it with Cancel or Escape,
and the plan stays proposed. "No" is therefore a question like any other. A plan that first needs a tick on its card
(stopping agents, risky texts) is not opened by voice. No other word is read from your speech, and none at all from
what a model answered. If the browser still asks for the microphone when you let go, nothing is recorded: press again.
When the concierge goes on as a real agent, what you say only goes into the box.

## Settings

Speech servers, providers, keys, voices and limits are settings of the `voice` plugin. This plugin has one:

| Setting                                | Default | Who may change it                                         |
| -------------------------------------- | ------- | --------------------------------------------------------- |
| `[plugins.concierge-voice] default_on` | `false` | the owner, in the web settings or `config.toml` (restart) |

It says whether voice mode starts on, on a device that never chose.

## Privacy and security

- Recorded audio and the text to speak go where the `voice` plugin is set to send them, and nowhere else. Check there
  before talking: the buttons here do not name the destination.
- What is spoken is the answer as the concierge stores it (redacted), made readable: no code, links or ids.
- Nothing about speech is stored or logged by this plugin. The browser remembers only whether voice mode is on.
- Only a signed-in device of the owner can use it. A viewer sees nothing of it, and agents cannot reach its routes.
- It sends nothing to agents and calls no plan route.

## Limits / not verified yet

- The tests use a stand-in speech server and a generated tone for the microphone. No real speech service, no real
  microphone on a phone and no real model has been tried with this plugin.

## Development

```
git clone https://github.com/Vasissualiyp/orberad-concierge-voice orberad-concierge-voice && cd orberad-concierge-voice
python -m venv .venv
.venv/bin/pip install -e "<orberad checkout>[dev]" -e ".[dev]"
.venv/bin/python -m pytest            # no PYTHONPATH needed
scripts/check fast                    # ruff, eslint, prettier, sizes, unit and JavaScript tests
scripts/check e2e                     # the browser tests (Playwright)
orberad plugin check .
```

The browser tests run all three plugins on a real server. They find the other two as packages installed with `-e` from
their checkouts, or through `ORBERAD_CONCIERGE=<checkout>` and `ORBERAD_VOICE=<checkout>`; without them they are skipped, with
the reason. No test starts a real model or a real agent or reaches a real speech service: the speech server and the
microphone are the fakes of `orberad_voice.testing`. Tests with agents in them need `tmux`.

The lint and JavaScript tests need Node.

## Licence

AGPL-3.0-or-later. See [LICENSE](LICENSE).
