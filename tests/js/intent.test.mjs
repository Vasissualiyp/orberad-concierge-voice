import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  HOLD_MS,
  intent,
  plain,
  release,
} from '../../src/orberad_concierge_voice/static/logic/intent.js';

test('a title is said without its markup, addresses and ids', () => {
  const said = {
    '**Draw** the `chart` _twice_': 'Draw the chart twice',
    '## Tests\n* north\n1) south | east': 'Tests north south east',
    'Read [the guide](https://docs.example.com/tests) first': 'Read the guide first',
    'Open https://docs.example.com/tests today': 'Open today',
    'Undo 9d0c4b7e21 of 5f0e6a1c-77aa-4b3d-9c21-0d9e8f7a6b5c': 'Undo of',
    'Send feedback on log 0.9': 'Send feedback on log 0.9',
  };
  for (const [title, line] of Object.entries(said)) assert.equal(plain(title), line);
  assert.equal(plain(undefined), '');
});

const WORDS = {
  stop: ['stop', 'quiet', 'be quiet', 'shut up', 'enough'],
  repeat: ['repeat', 'say that again', 'again'],
  confirm: ['yes', 'yeah', 'yep', 'confirm', 'do it', 'go ahead', 'run it'],
  'cancel-sheet': ['no', 'cancel', 'never mind'],
};

test('a command is a whole utterance, however it is written', () => {
  for (const [kind, words] of Object.entries(WORDS)) {
    for (const word of words) {
      const env = { openPlans: 1, sheetOpen: true };
      const spelled = ` ${word[0].toUpperCase()}${word.slice(1).replace(' ', '  ')}.! `.trimEnd();
      assert.equal(intent(word, env), kind, word);
      assert.equal(intent(spelled, env), kind, spelled);
      assert.equal(intent(`${word} the chart view`, env), 'ask', word);
      assert.equal(intent(`please ${word}`, env), 'ask', word);
    }
  }
  assert.equal(intent('', {}), 'ask');
});

test('yes opens a sheet only with exactly one open plan, no closes only an open sheet', () => {
  for (const word of WORDS.confirm) {
    for (const openPlans of [undefined, null, 0, 2, 7, '1', true])
      assert.equal(intent(word, { openPlans }), 'ask', `${word} ${openPlans}`);
  }
  for (const word of WORDS['cancel-sheet']) assert.equal(intent(word), 'ask');
});

test('letting go sends a hold, keeps a tap, and gives up what never began to record', () => {
  const held = { started: true, ms: HOLD_MS };
  const tapped = { started: true, ms: HOLD_MS - 1 };
  assert.equal(HOLD_MS, 300);
  assert.equal(release({ ...held, state: 'recording' }), 'send');
  assert.equal(release({ ...held, state: 'asking' }), 'cancel');
  assert.equal(release({ ...held, state: 'idle' }), 'keep', 'refused, or ended by itself');
  assert.equal(release({ ...held, state: 'sending' }), 'keep');
  for (const state of ['asking', 'recording']) assert.equal(release({ ...tapped, state }), 'keep');
  // the press that ended a recording does nothing more when it is let go
  assert.equal(release({ started: false, ms: 5000, state: 'recording' }), 'keep');
});
