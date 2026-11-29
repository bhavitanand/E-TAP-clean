// Trusted domains and retention belong to a signed-in account. When a save is refused because
// nobody is signed in, say what to do instead of blaming what the person typed.
export const SIGN_IN_TO_SAVE = 'Sign in under Account on the Settings page to save this. Trusted domains and retention belong to your account.';

export function settingsSaveError(error, fallback) {
  return error?.response?.status === 401 ? SIGN_IN_TO_SAVE : fallback;
}
