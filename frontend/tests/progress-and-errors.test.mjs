import test from 'node:test';
import assert from 'node:assert/strict';
import { describeProgress, nextAnnouncement } from '../src/utils/progressAnnouncement.js';
import { describeRenderError, isChunkLoadError } from '../src/utils/errorMessage.js';

const stages = (...states) => states.map((state, i) => ({ key: `s${i}`, label: `Stage ${i + 1}`, state, detail: null }));

test('the running step is announced with its position', () => {
  assert.equal(describeProgress(stages('done', 'running', 'pending')), 'Step 2 of 3: Stage 2.');
});

test('nothing is said before there is anything to say', () => {
  assert.equal(describeProgress([]), '');
  assert.equal(describeProgress(undefined), '');
  assert.equal(describeProgress(stages('pending', 'pending')), 'Analysis started.');
});

test('between steps the finished count is announced instead of silence', () => {
  assert.equal(describeProgress(stages('done', 'done', 'pending')), '2 of 3 steps finished.');
});

test('skipped and not-set-up steps count as finished', () => {
  assert.equal(describeProgress(stages('done', 'skipped', 'not_available', 'pending')), '3 of 4 steps finished.');
});

test('completion announces the verdict and score', () => {
  const sentence = describeProgress(stages('done', 'done'), { finished: true, result: { label: 'HIGH-RISK PHISHING', score: 92 } });
  assert.equal(sentence, 'Analysis complete. Verdict: HIGH-RISK PHISHING. Risk score 92 out of 100.');
  assert.equal(describeProgress(stages('done'), { finished: true }), 'Analysis complete.');
});

test('a failure names the step that failed and says why', () => {
  const list = stages('done', 'error');
  list[1].detail = 'Lookup timed out.';
  assert.equal(describeProgress(list, { failed: true }), 'Analysis stopped at Stage 2. Lookup timed out.');
  assert.equal(describeProgress(stages('done'), { failed: true }), 'Analysis stopped.');
});

test('failure wins over finished', () => {
  assert.match(describeProgress(stages('error'), { failed: true, finished: true }), /stopped/);
});

test('the same sentence is never spoken twice in a row', () => {
  const running = stages('done', 'running', 'pending');
  const first = nextAnnouncement('', running, {});
  assert.equal(first, 'Step 2 of 3: Stage 2.');
  assert.equal(nextAnnouncement(first, running, {}), '');
  assert.equal(nextAnnouncement(first, stages('done', 'done', 'running'), {}), 'Step 3 of 3: Stage 3.');
});

test('download failures are told apart from drawing failures', () => {
  for (const message of ['Failed to fetch dynamically imported module: https://x/assets/Dashboard-abc.js',
    'error loading dynamically imported module', 'Importing a module script failed.', 'Loading chunk 12 failed.']) {
    assert.equal(isChunkLoadError(new Error(message)), true, message);
    assert.equal(describeRenderError(new Error(message)).kind, 'download');
  }
  assert.equal(isChunkLoadError(new TypeError("Cannot read properties of undefined (reading 'map')")), false);
  assert.equal(describeRenderError(new TypeError('x')).kind, 'render');
  assert.equal(isChunkLoadError(null), false);
});

test('the wording never repeats the error text, which can hold report content', () => {
  const secret = 'payroll-victim@example.org invoice-4471.pdf';
  const message = describeRenderError(new Error(`cannot render ${secret}`));
  assert.ok(!JSON.stringify(message).includes('payroll-victim'));
  assert.ok(message.title && message.body && message.action);
});

import { entryScripts, overBudget, ENTRY_BUDGET_BYTES } from '../scripts/check-bundle.mjs';

test('the bundle guard finds the entry script and flags only what is over budget', () => {
  const html = '<html><head><script type="module" crossorigin src="/assets/index-AbC123.js"></script><link rel="stylesheet" href="/assets/x.css"></head></html>';
  assert.deepEqual(entryScripts(html), ['assets/index-AbC123.js']);
  assert.deepEqual(overBudget({ a: ENTRY_BUDGET_BYTES, b: ENTRY_BUDGET_BYTES + 1 }), [['b', ENTRY_BUDGET_BYTES + 1]]);
  assert.deepEqual(entryScripts('<html></html>'), []);
});
