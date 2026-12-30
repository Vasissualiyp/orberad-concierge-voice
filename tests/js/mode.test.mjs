import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  planLine,
  readMode,
  writeMode,
} from '../../src/orberad_concierge_voice/static/logic/mode.js';

function device() {
  const kept = new Map();
  return {
    getItem: (key) => kept.get(key) ?? null,
    setItem: (key, value) => kept.set(key, String(value)),
  };
}

test('a device that never chose starts as the server says, then keeps its choice', () => {
  const storage = device();
  assert.equal(readMode(storage), false);
  assert.equal(readMode(storage, true), true);
  writeMode(storage, false);
  assert.equal(readMode(storage, true), false);
  writeMode(storage, true);
  assert.equal(readMode(storage, false), true);
});

test('a browser without storage starts from the default each time', () => {
  const refuse = () => {
    throw new Error('storage is off');
  };
  const storage = { getItem: refuse, setItem: refuse };
  writeMode(storage, true);
  assert.equal(readMode(storage, false), false);
  assert.equal(readMode(storage, true), true);
});

test('the line said for a plan', () => {
  assert.equal(
    planLine('Draw the chart', 1),
    'Plan: Draw the chart, 1 agent. Tap Confirm to run it.',
  );
  assert.equal(
    planLine('Name the tasks', 6),
    'Plan: Name the tasks, 6 agents. Tap Confirm to run it.',
  );
});
