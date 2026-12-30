// Beside the concierge's box: the microphone, the voice mode toggle and what is going on. Voice
// mode off: the microphone dictates at the caret and sends nothing. On: push to talk, and what was
// said is handled here (stop, repeat, yes or a question).

import { micIcon } from './icons.js';
import { intent, release } from './logic/intent.js';
import { OFFLINE } from './speech.js';

const HELP_ON = 'Push to talk: hold, or tap to start and tap to stop';
const HELP_OFF = 'Dictate';
const SAID = { recording: 'Listening', sending: 'Sending' };
const EARLY = 'The microphone was not ready: press again';
const UNSENT = 'Not sent: your words are in the box';
const NOTE_MS = 8000;
const QUIET = { focus: false }; // a phone would open its keyboard

let count = 0;

function el(tag, cls, text) {
  const node = document.createElement(tag);
  node.className = cls;
  if (text) node.textContent = text;
  return node;
}

function clock(ms) {
  const s = Math.floor(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export function composerAction(speech) {
  return {
    id: 'concierge-voice',
    order: 20,
    mount(host, ctx) {
      const view = new Composer(speech, host, ctx);
      return { destroy: () => view.destroy() };
    },
  };
}

class Composer {
  constructor(speech, host, ctx) {
    Object.assign(this, { speech, host, ctx });
    this.id = `concierge-voice:${++count}`;
    this.press = null; // {id, t0, started} while the pointer holds the microphone
    this.ending = null; // 'click' or 'key': the press that ended the recording
    this.before = ''; // what stood in the box before the transcript
    this.note = '';
    this.gone = false;
    this.unhook = null; // Send waits for the words while a recording runs
    this.snap = { state: 'idle', holder: null, elapsedMs: 0 };
    this.target = {
      id: this.id,
      label: 'Concierge',
      text: () => this.ctx.text(),
      insert: (piece, options) => this.insert(piece, options),
      onFinal: (text) => void this.heard(text),
    };
    this.build();
    this.offs = [
      speech.recorder()?.subscribe((snap) => this.follow(snap)),
      speech.speaker()?.subscribe(() => this.paint()),
      speech.subscribe(() => this.paint()),
    ];
    this.paint();
  }

  build() {
    this.root = el('span', 'cv');
    this.mic = el('button', 'btn icon-btn cv-mic');
    this.mic.type = 'button';
    this.mic.setAttribute('aria-label', 'Microphone');
    this.mic.append(micIcon());
    this.mode = el('button', 'btn cv-mode', 'Voice mode');
    this.mode.type = 'button';
    this.said = el('span', 'cv-said');
    this.said.setAttribute('role', 'status');
    this.said.setAttribute('aria-live', 'polite');
    this.time = el('span', 'cv-time');
    this.time.setAttribute('aria-hidden', 'true');
    this.root.append(this.mic, this.mode, this.said, this.time);
    this.host.append(this.root);
    this.mic.addEventListener('pointerdown', (e) => this.down(e));
    this.mic.addEventListener('pointerup', (e) => this.up(e));
    this.mic.addEventListener('pointercancel', (e) => this.lost(e));
    this.mic.addEventListener('lostpointercapture', (e) => this.lost(e));
    this.mic.addEventListener('click', (e) => this.click(e));
    this.mic.addEventListener('contextmenu', (e) => e.preventDefault());
    this.mic.addEventListener('keydown', (e) => e.repeat && e.preventDefault());
    this.mode.addEventListener('click', () => {
      this.speech.speaker()?.unlock();
      this.speech.setMode(!this.speech.mode());
    });
  }

  /** The recorder's state, as far as this box goes. */
  get mine() {
    return this.snap.holder === this.id ? this.snap.state : 'idle';
  }

  get deaf() {
    return Boolean(this.speech.recorder()?.offline().offline);
  }

  get voice() {
    return this.speech.mode() && this.speech.canSpeak();
  }

  follow(snap) {
    this.snap = snap;
    if (['recording', 'sending'].includes(this.mine)) {
      this.unhook ??= this.ctx.beforeSend(() => this.speech.recorder().finish(this.id));
    } else {
      this.unhook?.();
      this.unhook = null;
    }
    this.paint();
  }

  /** A press on the microphone, in either mode: silence first, then start, end or give up. */
  toggle(via) {
    const { speech, mine } = this;
    const recorder = speech.recorder();
    speech.stop();
    this.tell('');
    if (mine === 'sending') return;
    if (mine === 'asking') return recorder.cancel(this.id);
    if (mine === 'idle' && this.deaf) return;
    speech.speaker()?.unlock();
    this.ending = mine === 'recording' ? via : null;
    void recorder.toggle(this.target);
  }

  down(event) {
    if (!event.isTrusted || !this.voice || event.button !== 0 || this.press) return;
    event.preventDefault();
    try {
      this.mic.setPointerCapture(event.pointerId);
    } catch {
      // the pointer is gone already
    }
    this.press = { id: event.pointerId, t0: performance.now(), started: this.mine === 'idle' };
    this.toggle('click');
  }

  up(event) {
    const { press } = this;
    if (press?.id !== event.pointerId) return;
    this.press = null;
    const ms = performance.now() - press.t0;
    const next = release({ started: press.started, ms, state: this.mine });
    if (next === 'send') this.toggle('click');
    if (next !== 'cancel') return;
    this.speech.recorder().cancel(this.id);
    this.tell(EARLY);
  }

  /** The browser took the pointer away: nobody let go, so nothing is sent. */
  lost(event) {
    const { press } = this;
    if (press?.id !== event.pointerId) return;
    this.press = null;
    if (press.started) this.speech.recorder().cancel(this.id);
  }

  click(event) {
    // in voice mode the pointer presses are handled above; detail 0 is the keyboard
    if (!event.isTrusted || (this.voice && event.detail !== 0)) return;
    this.toggle(event.detail === 0 ? 'key' : 'click');
  }

  insert(piece, { focus } = {}) {
    this.before = this.ctx.text().value;
    this.ctx.insert(piece, { focus: this.voice ? false : focus });
  }

  /** The transcript stands in the box. Only a press that ended the recording does more. */
  async heard(text) {
    const via = this.ending;
    const { speech, ctx, before } = this;
    this.ending = null;
    if (!via || !this.voice || speech.promoted()) return;
    const whole = ctx.text().value;
    const found = intent(text, { openPlans: 1 });
    if (found === 'ask') return this.ask(text, via, whole);
    ctx.set(before, QUIET); // a command does not stay in the box, where Send would send it
    if (found === 'stop') {
      speech.stop();
      speech.stopTurn();
    } else if (found === 'repeat') speech.repeat();
    else {
      const plans = await speech.openPlans().catch(() => []);
      if (this.gone || document.hidden || this.mine !== 'idle') return;
      if (plans.length === 1) speech.confirm();
      else await this.ask(text, via, whole);
    }
  }

  /** Sends what was said, alone, and gives the box back what stood in it before; `whole`, both
   * together, when nothing was sent. */
  async ask(text, via, whole) {
    const { ctx, before } = this;
    ctx.set(text, QUIET);
    const sent = await this.speech.ask(() => ctx.submit(via, { spoken: true }));
    if (this.gone) return;
    const left = ctx.text().value;
    if (sent && !left) ctx.set(before, QUIET);
    if (sent) return;
    if (left === text) ctx.set(whole, QUIET);
    this.tell(UNSENT);
  }

  tell(note) {
    clearTimeout(this.timer);
    this.note = note;
    if (note) this.timer = setTimeout(() => this.tell(''), NOTE_MS);
    this.paint();
  }

  paint() {
    const { speech, voice, deaf } = this;
    const state = this.mine;
    this.root.hidden = !speech.canDictate();
    this.mode.hidden = !speech.canSpeak();
    this.mode.setAttribute('aria-pressed', String(speech.mode()));
    const offline = deaf || (voice && speech.offline());
    this.mic.title = offline ? OFFLINE : voice ? HELP_ON : HELP_OFF;
    this.mode.title = offline ? OFFLINE : 'Voice mode';
    for (const node of [this.mic, this.mode]) node.toggleAttribute('data-offline', offline);
    if (deaf && state === 'idle') this.mic.setAttribute('aria-disabled', 'true');
    else this.mic.removeAttribute('aria-disabled');
    this.mic.dataset.state = state;
    this.mic.setAttribute('aria-pressed', String(state === 'recording'));
    const talking = speech.speaker()?.state() !== 'idle' && speech.current() !== null;
    const word = SAID[state] ?? (talking ? 'Speaking' : this.note);
    if (this.said.textContent !== word) this.said.textContent = word;
    this.time.textContent = state === 'recording' ? clock(this.snap.elapsedMs) : '';
  }

  destroy() {
    this.gone = true;
    for (const off of this.offs) off?.();
    this.unhook?.();
    clearTimeout(this.timer);
    this.speech.recorder()?.cancel(this.id);
    this.speech.stop();
    this.root.remove();
  }
}
