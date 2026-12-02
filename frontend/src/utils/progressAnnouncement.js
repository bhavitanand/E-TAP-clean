/**
 * What a screen reader should hear while an analysis runs.
 *
 * The timeline changes on screen (a row lights up, a cat moves), which a screen reader user never
 * perceives. This turns the same stage list into one short sentence, and only speaks again when the
 * sentence changes, so a ticking timer or a re-render never repeats it.
 */
const SETTLED = new Set(['done', 'skipped', 'not_available']);

/** The sentence for the current moment. Returns '' when there is nothing to say yet. */
export function describeProgress(stages, { finished = false, failed = false, result = null } = {}) {
  const list = Array.isArray(stages) ? stages : [];
  if (failed) {
    const broken = list.find((s) => s.state === 'error');
    return broken
      ? `Analysis stopped at ${broken.label}.${broken.detail ? ` ${broken.detail}` : ''}`
      : 'Analysis stopped.';
  }
  if (finished) {
    return result && result.label != null
      ? `Analysis complete. Verdict: ${result.label}. Risk score ${result.score} out of 100.`
      : 'Analysis complete.';
  }
  if (!list.length) return '';
  const running = list.findIndex((s) => s.state === 'running');
  if (running >= 0) return `Step ${running + 1} of ${list.length}: ${list[running].label}.`;
  const settled = list.filter((s) => SETTLED.has(s.state)).length;
  if (settled === 0) return 'Analysis started.';
  return `${settled} of ${list.length} steps finished.`;
}

/** The sentence to speak now, or '' if it is the same as the last one spoken. */
export function nextAnnouncement(previous, stages, state) {
  const sentence = describeProgress(stages, state);
  return sentence && sentence !== previous ? sentence : '';
}
