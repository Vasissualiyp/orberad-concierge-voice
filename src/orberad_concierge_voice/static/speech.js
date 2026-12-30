// What the page keeps between the microphone and the speaker buttons: voice mode, the speech that
// is on now, the last answer spoken and the questions this page asked by voice. Nothing is stored
// but the choice of voice mode; the queue and the playing are the voice plugin's.

import { plain } from './logic/intent.js';
import { planLine, readMode, writeMode } from './logic/mode.js';

export const BASE = '/api/x/concierge-voice';
export const OFFLINE = 'Speech offline, text only';

const VOICE_WORDS = 60;
const LOOK = 'Please read this plan on the screen and confirm it there.';

export function createSpeech(sdk, { storage = window.localStorage } = {}) {
  const listeners = new Set();
  const asked = new Set(); // turns asked by voice on this page and not ended yet
  const ended = new Set(); // turns that are over: a second view may tell of them once more
  let on = readMode(storage);
  let current = null; // the turn that is fetched or played, '' for a line of our own
  let generation = 0;
  let last = null; // the sentences of the answer spoken last
  let told = false; // that speech is offline
  let running = null; // the turn the concierge works on
  let sending = false; // a question asked by voice is on its way

  const recorder = () => sdk.services.get('voice.recorder', '>=1,<2');
  const speaker = () => sdk.services.get('voice.speaker', '>=1,<2');
  const concierge = () => sdk.services.require('concierge', '>=1.1,<2');

  function emit() {
    for (const fn of listeners) fn();
  }

  /** Speech to text is configured, and the browser can record. */
  const canDictate = () => Boolean(recorder()?.available());
  /** Speech output too: the voice mode toggle and the speaker buttons need both. */
  const canSpeak = () => canDictate() && Boolean(speaker()?.available());

  function tellOffline() {
    if (told) return;
    told = true;
    sdk.ui.toast(OFFLINE, { tone: 'warn' });
  }

  async function play(turn, sentences, mine) {
    current = turn;
    emit();
    const outcome = await speaker().speak(sentences);
    if (mine !== generation) return;
    current = null;
    if (outcome === 'down' || outcome === 'off') tellOffline();
    else if (outcome === 'done') told = false;
    emit();
  }

  function stop() {
    generation += 1;
    if (current === null) return; // what another plugin says is not ours to end
    current = null;
    speaker()?.stop();
    emit();
  }

  /** Read out the answer of a turn, at most `words` words. */
  async function speakTurn(turn, words) {
    stop();
    const mine = generation;
    current = turn;
    emit();
    let found;
    try {
      const path = `${BASE}/speech/${encodeURIComponent(turn)}?words=${words}`;
      found = await sdk.api.get(path);
    } catch (error) {
      if (mine !== generation) return;
      current = null;
      emit();
      sdk.ui.toast('The answer could not be read out.', { tone: 'warn' });
      console.warn('concierge-voice: no speech of the answer', error?.status);
      return;
    }
    if (mine !== generation) return;
    if (!found?.sentences?.length) {
      current = null;
      return emit();
    }
    last = found.sentences;
    await play(turn, last, mine);
  }

  function say(sentences) {
    stop();
    void play('', sentences, generation);
  }

  /** `concierge.turn`: a new question ends the speech; the answer of one that was asked by voice
   * here is read out, unless nobody listens or the microphone would hear it. */
  function turned({ turn, state, spoken } = {}) {
    if (state === 'running') {
      if (ended.has(turn)) return;
      if (running !== turn) stop();
      running = turn;
      if (sending && spoken) asked.add(turn);
      return;
    }
    if (running === turn) running = null;
    ended.add(turn);
    if (!asked.delete(turn) || state !== 'done' || !on || !canSpeak()) return;
    if (globalThis.document?.hidden || !['idle', 'error'].includes(recorder().state())) return;
    void speakTurn(turn, VOICE_WORDS);
  }

  return {
    recorder,
    speaker,
    canDictate,
    canSpeak,
    mode: () => on,
    setMode(next) {
      on = next;
      writeMode(storage, next);
      if (!next) stop();
      emit();
    },
    setDefault(value) {
      on = readMode(storage, value);
      emit();
    },
    current: () => current,
    offline: () => Boolean(speaker()?.offline().offline),
    speakTurn,
    stop,
    turned,
    /** `send` asks a question by voice; its answer will be read out. */
    async ask(send) {
      sending = true;
      try {
        return await send();
      } finally {
        sending = false;
      }
    },
    repeat() {
      if (last) say(last);
    },
    /** The concierge's Stop button. */
    stopTurn: () => concierge().stop(),
    promoted: () => concierge().promoted(),
    openPlans: () => concierge().openPlans(),
    /** Opens the concierge's sheet and says what it asks about. A person presses, nobody else. */
    confirm() {
      const plan = concierge().openConfirm();
      say([plan ? planLine(plain(plan.title), plan.agents) : LOOK]);
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
  };
}
