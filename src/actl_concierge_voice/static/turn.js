// The speaker button under a finished answer: press to hear it, press again to stop.

import { speakerIcon } from './icons.js';
import { OFFLINE } from './speech.js';

const READ_WORDS = 200;

export function turnAction(speech) {
  return {
    id: 'concierge-voice',
    order: 20,
    applies: (turn) => (turn.state === 'done' || turn.state === 'stopped') && Boolean(turn.text),
    mount(host, ctx) {
      const id = ctx.turn.id;
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn icon-btn cv-say';
      button.append(speakerIcon());
      host.append(button);

      function paint() {
        const playing = speech.current() === id;
        const offline = speech.offline();
        button.hidden = !speech.canSpeak();
        button.setAttribute('aria-pressed', String(playing));
        if (offline) button.setAttribute('aria-disabled', 'true');
        else button.removeAttribute('aria-disabled');
        const title = offline ? OFFLINE : playing ? 'Stop' : 'Play the answer aloud';
        button.title = title;
        button.setAttribute('aria-label', title);
      }

      button.addEventListener('click', () => {
        if (speech.current() === id) return speech.stop();
        if (speech.offline()) return;
        speech.speaker().unlock();
        void speech.speakTurn(id, READ_WORDS);
      });

      const stops = [speech.subscribe(paint), speech.recorder()?.subscribe(paint)];
      paint();
      return {
        destroy() {
          for (const stop of stops) stop?.();
          if (speech.current() === id) speech.stop();
          button.remove();
        },
      };
    },
  };
}
