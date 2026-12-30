import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createSpeech } from '../../src/orberad_concierge_voice/static/speech.js';

const ANSWER = ['The chart is drawn.', 'The tasks have names.'];

function world({ tts = true, outcome = 'done' } = {}) {
  const w = { said: [], toasts: [], read: [], stops: 0, recording: 'idle', opens: null, outcome };
  const services = {
    'voice.recorder': { available: () => true, state: () => w.recording },
    'voice.speaker': {
      available: () => tts,
      offline: () => ({ offline: false }),
      stop: () => (w.stops += 1),
      speak: async (sentences) => {
        w.said.push(sentences);
        return w.outcome;
      },
    },
    concierge: { openConfirm: () => w.opens },
  };
  const kept = {};
  const storage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => (kept[k] = v) };
  const sdk = {
    services: { get: (name) => services[name], require: (name) => services[name] },
    ui: { toast: (text) => w.toasts.push(text) },
    api: {
      get: async (path) => {
        w.read.push(path);
        return { sentences: ANSWER };
      },
    },
  };
  w.speech = createSpeech(sdk, { storage });
  /** Ask by voice, as the composer does. */
  w.ask = (turn) =>
    w.speech.ask(async () => w.speech.turned({ turn, state: 'running', spoken: true }));
  w.end = async (turn, state = 'done') => {
    w.speech.turned({ turn, state, spoken: true });
    await settle();
  };
  return w;
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

test('the answer of a question asked by voice here is read out once', async () => {
  const w = world();
  w.speech.setMode(true);
  await w.ask('ct-a');
  await w.end('ct-a');
  // a second view of the same thread tells of the turn again, late
  w.speech.turned({ turn: 'ct-a', state: 'running', spoken: true });
  await w.end('ct-a');
  assert.deepEqual(w.read, ['/api/x/concierge-voice/speech/ct-a?words=60']);
  assert.deepEqual(w.said, [ANSWER]);
});

test('a second view that tells of a turn late does not end its speech', async () => {
  const w = world({ outcome: 'done' });
  w.speech.setMode(true);
  await w.ask('ct-a');
  w.speech.turned({ turn: 'ct-a', state: 'done', spoken: true });
  w.speech.turned({ turn: 'ct-a', state: 'running', spoken: true });
  assert.equal(w.speech.current(), 'ct-a');
  assert.equal(w.stops, 0);
});

test('nothing else is read out by itself', async () => {
  const w = world();
  await w.ask('ct-off');
  await w.end('ct-off');
  w.speech.setMode(true);
  // asked by voice on another device: that one speaks
  w.speech.turned({ turn: 'ct-there', state: 'running', spoken: true });
  await w.end('ct-there');
  await w.ask('ct-failed');
  await w.end('ct-failed', 'failed');
  await w.ask('ct-stopped');
  await w.end('ct-stopped', 'stopped');
  for (const state of ['asking', 'recording', 'sending']) {
    await w.ask(`ct-${state}`);
    w.recording = state; // the microphone would hear it
    await w.end(`ct-${state}`);
  }
  assert.deepEqual(w.said, []);
  const mute = world({ tts: false });
  mute.speech.setMode(true);
  await mute.ask('ct-b');
  await mute.end('ct-b');
  assert.deepEqual(mute.read, []);
});

test('a hidden page stays silent', async () => {
  const w = world();
  w.speech.setMode(true);
  await w.ask('ct-a');
  globalThis.document = { hidden: true };
  try {
    await w.end('ct-a');
  } finally {
    delete globalThis.document;
  }
  assert.deepEqual(w.said, []);
});

test('a new question ends the speech, and what is not ours is left alone', async () => {
  const w = world();
  w.speech.stop();
  assert.equal(w.stops, 0, 'another plugin may be speaking');
  const reading = w.speech.speakTurn('ct-a', 200);
  w.speech.turned({ turn: 'ct-b', state: 'running' });
  await reading;
  assert.equal(w.stops, 1);
  assert.deepEqual(w.said, [], 'stopped before the text came');
});

test('repeat says the last answer again, and nothing before there was one', async () => {
  const w = world();
  w.speech.repeat();
  await w.speech.speakTurn('ct-a', 200);
  w.speech.repeat();
  await settle();
  assert.deepEqual(w.said, [ANSWER, ANSWER]);
});

test('speech that is down is told once, and again only after it worked', async () => {
  const w = world({ outcome: 'down' });
  for (const turn of ['ct-a', 'ct-b']) await w.speech.speakTurn(turn, 200);
  assert.deepEqual(w.toasts, ['Speech offline, text only']);
  w.outcome = 'done';
  await w.speech.speakTurn('ct-c', 200);
  w.outcome = 'down';
  await w.speech.speakTurn('ct-d', 200);
  assert.equal(w.toasts.length, 2);
});

test('what is said for a plan is what the concierge opened', async () => {
  const w = world();
  w.opens = { id: 'cp-9', title: '**Draw** the chart', agents: 3 };
  w.speech.confirm();
  await settle();
  w.opens = null; // it needs its tick on the card first
  w.speech.confirm();
  await settle();
  assert.deepEqual(w.said, [
    ['Plan: Draw the chart, 3 agents. Tap Confirm to run it.'],
    ['Please read this plan on the screen and confirm it there.'],
  ]);
});
