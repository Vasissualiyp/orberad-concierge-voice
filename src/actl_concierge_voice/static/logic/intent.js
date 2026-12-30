// Pure rules of talking to the concierge: what an utterance asks for, what letting go of the
// microphone does and the plain form of a title that is read back. No DOM, no imports.

export const HOLD_MS = 300;

/** Plain spoken text of a plan's title: markdown markers, URLs and hashes out; the server redacts again. */
export function plain(text) {
  let s = String(text ?? '');
  s = s.replace(/```[\s\S]*?```/g, ' ');
  s = s.replace(/https?:\/\/[^\s<>()]+/g, ' ');
  s = s.replace(
    /\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b/g,
    ' ',
  );
  s = s.replace(/\b(?=[a-fA-F]*\d)[0-9a-fA-F]{7,64}\b/g, ' ');
  s = s
    .replace(/`([^`]*)`/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/__([^_]+)__/g, '$1')
    .replace(/\*([^*\n]+)\*/g, '$1')
    .replace(/(^|\s)_([^_\n]+)_(?=\s|[.,;:!?]|$)/g, '$1$2');
  s = s.replace(/^\s{0,3}#{1,6}\s+/gm, '').replace(/^\s*(?:[-*•]|\d+[.)])\s+/gm, '');
  s = s
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/[|]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return s;
}

/**
 * What one whole utterance asks for: 'stop' | 'repeat' | 'confirm' | 'cancel-sheet' | 'ask'.
 * 'confirm' only opens the sheet of the one open plan. The sheet is modal: while it is open the
 * microphone cannot be pressed, so the composer never gives `sheetOpen`.
 */
export function intent(text, { openPlans = 0, sheetOpen = false } = {}) {
  const s = String(text ?? '')
    .toLowerCase()
    .replace(/[?.!,;…]+$/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  if (['stop', 'quiet', 'be quiet', 'shut up', 'enough'].includes(s)) return 'stop';
  if (['repeat', 'say that again', 'again'].includes(s)) return 'repeat';
  if (['yes', 'yeah', 'yep', 'confirm', 'do it', 'go ahead', 'run it'].includes(s))
    return openPlans === 1 ? 'confirm' : 'ask';
  if (['no', 'cancel', 'never mind'].includes(s)) return sheetOpen ? 'cancel-sheet' : 'ask';
  return 'ask';
}

/**
 * What letting go of the microphone does. `started`: this press began the recording; `state`: the
 * recorder's state now.
 * @returns {'send'|'cancel'|'keep'} 'cancel': the browser still asks for the microphone, and must
 *   not begin to record when nobody holds the button any more; 'keep': a tap, the next one ends it
 */
export function release({ started, ms, state }) {
  if (!started || ms < HOLD_MS) return 'keep';
  if (state === 'recording') return 'send';
  return state === 'asking' ? 'cancel' : 'keep';
}
