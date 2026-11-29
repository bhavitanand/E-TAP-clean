import test from 'node:test';
import assert from 'node:assert/strict';
import { settingsSaveError, SIGN_IN_TO_SAVE } from '../src/utils/settingsErrors.js';

test('a refused save from a signed-out visitor says to sign in', () => {
  assert.equal(settingsSaveError({ response: { status: 401 } }, 'fallback'), SIGN_IN_TO_SAVE);
});

test('other failures keep their own message', () => {
  assert.equal(settingsSaveError({ response: { status: 400 } }, 'Use plain domain names.'), 'Use plain domain names.');
  assert.equal(settingsSaveError(new Error('Network Error'), 'Check your connection.'), 'Check your connection.');
  assert.equal(settingsSaveError(undefined, 'x'), 'x');
});
