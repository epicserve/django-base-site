import { describe, expect, test } from 'vitest';
import { initAppStore } from './app';

describe('noteVersion', () => {
  test('takes the first build it hears of as the page’s own', () => {
    const appStore = initAppStore();

    appStore.noteVersion('app-old111.js');

    expect(appStore.version).toBe('app-old111.js');
    expect(appStore.updateAvailable).toBe(false);
  });

  test('offers a reload when the server names another build, and keeps the page’s own', () => {
    const appStore = initAppStore();
    appStore.noteVersion('app-old111.js');

    appStore.noteVersion('app-old111.js');
    expect(appStore.updateAvailable).toBe(false);

    appStore.noteVersion('app-new222.js');
    expect(appStore.updateAvailable).toBe(true);
    expect(appStore.version).toBe('app-old111.js');
  });

  test('ignores a missing or empty build', () => {
    const appStore = initAppStore();
    appStore.noteVersion('app-old111.js');

    for (const version of [null, undefined, '']) appStore.noteVersion(version);

    expect(appStore.version).toBe('app-old111.js');
    expect(appStore.updateAvailable).toBe(false);
  });
});
