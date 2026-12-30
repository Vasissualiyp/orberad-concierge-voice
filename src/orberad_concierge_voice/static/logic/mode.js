// Whether voice mode is on, remembered per device. Pure: the storage is passed in.

export const MODE_KEY = 'orberad.concierge-voice.mode';

/** The remembered choice, else `fallback`. */
export function readMode(storage, fallback = false) {
  try {
    const found = storage.getItem(MODE_KEY);
    return found === '1' || found === '0' ? found === '1' : fallback;
  } catch {
    return fallback;
  }
}

export function writeMode(storage, on) {
  try {
    storage.setItem(MODE_KEY, on ? '1' : '0');
  } catch {
    // a device that keeps nothing starts from the default each time
  }
}

/** "Plan: <title>, N agents. Tap Confirm to run it." */
export function planLine(title, agents) {
  const n = Number(agents) || 0;
  return `Plan: ${title || 'Plan'}, ${n} agent${n === 1 ? '' : 's'}. Tap Confirm to run it.`;
}
