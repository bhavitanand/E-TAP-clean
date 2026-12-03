// Secret keys for the reports this browser made or was given a link to.
// Without its key (or the owner's sign-in) the server will not show a report.
const STORE = 'etap.reportKeys';
const MAX = 200;

function read() {
  try { return JSON.parse(window.localStorage.getItem(STORE)) || []; } catch { return []; }
}

export function rememberKey(id, key) {
  if (!id || !/^[A-Za-z0-9_-]{20,100}$/.test(key || '')) return;
  try {
    const rest = read().filter(([, k]) => k !== key);
    window.localStorage.setItem(STORE, JSON.stringify([[id, key], ...rest].slice(0, MAX)));
  } catch { /* storage is blocked: the report stays open only while on screen */ }
}

export function keyHeader() {
  return read().map(([, k]) => k).join(',');
}
