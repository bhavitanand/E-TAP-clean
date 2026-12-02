// Fails the build if the first-load script grows past its budget, so the code splitting cannot erode unnoticed.
// Run after `npm run build`:  npm run check:bundle
import { readFileSync, statSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ENTRY_BUDGET_BYTES = 300 * 1024; // the entry was 1,827 kB before the screens were split out

export function entryScripts(html) {
  return [...html.matchAll(/<script[^>]+type="module"[^>]+src="([^"]+)"/g)].map((m) => m[1].replace(/^\//, ''));
}

export function overBudget(sizes, limit = ENTRY_BUDGET_BYTES) {
  return Object.entries(sizes).filter(([, bytes]) => bytes > limit);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const dist = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist');
  const scripts = entryScripts(readFileSync(join(dist, 'index.html'), 'utf8'));
  if (!scripts.length) { console.error('No entry script found in dist/index.html. Run the build first.'); process.exit(1); }
  const sizes = Object.fromEntries(scripts.map((s) => [s, statSync(join(dist, s)).size]));
  for (const [file, bytes] of Object.entries(sizes)) console.log(`${file}: ${(bytes / 1024).toFixed(0)} kB (budget ${ENTRY_BUDGET_BYTES / 1024} kB)`);
  const bad = overBudget(sizes);
  if (bad.length) { console.error('First-load script is over budget. Load heavy code with import() instead.'); process.exit(1); }
}
