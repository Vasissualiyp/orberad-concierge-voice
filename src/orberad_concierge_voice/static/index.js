// Concierge voice: the entry module. It puts the microphone beside the concierge's box and a
// speaker under each answer, and ends the speech when the person is done with it.

import { composerAction } from './composer.js';
import { BASE, createSpeech } from './speech.js';
import { turnAction } from './turn.js';

const REGION = '[role="region"][aria-label="Concierge"]';

export function register(sdk) {
  const speech = createSpeech(sdk);
  sdk.points.contribute('concierge.composer_actions', composerAction(speech));
  sdk.points.contribute('concierge.turn_actions', turnAction(speech));
  sdk.events.on('concierge.turn', (turn) => speech.turned(turn));

  // a viewer (403) keeps the default, which is off
  sdk.api.get(`${BASE}/state`).then(
    (state) => speech.setDefault(state?.default_on === true),
    (error) => console.warn('concierge-voice: no state', error?.status),
  );

  document.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== 'Escape' || speech.current() === null) return;
      if (!event.target.closest?.(REGION)) return;
      event.preventDefault();
      event.stopPropagation();
      speech.stop();
    },
    true,
  );
  document.addEventListener('visibilitychange', () => document.hidden && speech.stop());
  window.addEventListener('pagehide', () => speech.stop());
}
