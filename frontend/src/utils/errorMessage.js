/**
 * Wording for a screen that failed to draw. Never includes a stack or the error's own text, which can
 * hold file names or report content; the details go to the console for whoever is debugging.
 */
const CHUNK_PATTERNS = [
  /failed to fetch dynamically imported module/i,
  /error loading dynamically imported module/i,
  /importing a module script failed/i,
  /loading (css )?chunk [\w-]+ failed/i,
];

/** True when a lazily loaded part of the app could not be downloaded (offline, or a new version was deployed). */
export function isChunkLoadError(error) {
  const text = `${error?.name || ''} ${error?.message || ''}`;
  return CHUNK_PATTERNS.some((pattern) => pattern.test(text));
}

export function describeRenderError(error) {
  if (isChunkLoadError(error)) {
    return {
      kind: 'download',
      title: 'Part of the page could not be downloaded',
      body: 'Check your connection and try again. If E-TAP was just updated, reloading the page fetches the new version.',
      action: 'Reload the page',
    };
  }
  return {
    kind: 'render',
    title: 'This screen hit a problem',
    body: 'Nothing you analysed was lost or changed. You can try this screen again, or go back to the overview.',
    action: 'Try again',
  };
}
