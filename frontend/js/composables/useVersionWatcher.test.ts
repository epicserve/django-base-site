import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { api } from '@/utils/api';
import { initAppStore, type AppStore } from '@/stores/app';
import { startVersionWatcher } from './useVersionWatcher';

vi.mock('@/utils/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/utils/api')>();
  return { ...actual, api: { GET: vi.fn() } };
});

const FIVE_MINUTES = 5 * 60 * 1000;

function serverVersion(version: string) {
  vi.mocked(api.GET).mockResolvedValue({ data: { version }, response: new Response() });
}

describe('startVersionWatcher', () => {
  let appStore: AppStore;
  let stop: (() => void) | undefined;
  let visibility: DocumentVisibilityState;

  beforeEach(() => {
    vi.useFakeTimers();
    visibility = 'visible';
    vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility);
    appStore = initAppStore();
    appStore.version = 'app-old111.js';
  });

  afterEach(() => {
    stop?.();
    stop = undefined;
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.resetAllMocks();
  });

  function start() {
    stop = startVersionWatcher(appStore);
  }

  async function switchTab(state: DocumentVisibilityState) {
    visibility = state;
    document.dispatchEvent(new Event('visibilitychange'));
    await vi.advanceTimersByTimeAsync(0);
  }

  test('offers a reload once the server reports a new build', async () => {
    serverVersion('app-new222.js');
    start();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES - 1);
    expect(api.GET).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(1);
    expect(api.GET).toHaveBeenCalledWith('/api/version/');
    expect(appStore.updateAvailable).toBe(true);
    expect(appStore.version).toBe('app-old111.js');
  });

  test('offers nothing while the server reports the build the page loaded', async () => {
    serverVersion('app-old111.js');
    start();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES * 3);
    expect(api.GET).toHaveBeenCalledTimes(3);
    expect(appStore.updateAvailable).toBe(false);
  });

  test('a page that loaded without a version takes the first one it gets as its own', async () => {
    appStore.version = null;
    serverVersion('app-new222.js');
    start();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES);
    expect(appStore.version).toBe('app-new222.js');
    expect(appStore.updateAvailable).toBe(false);
  });

  test('an empty version from the server is not a new build', async () => {
    serverVersion('');
    start();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES);
    expect(api.GET).toHaveBeenCalledTimes(1);
    expect(appStore.updateAvailable).toBe(false);
  });

  test('checks as soon as the tab is shown again, without waiting for the timer', async () => {
    serverVersion('app-new222.js');
    start();

    await switchTab('hidden');
    expect(api.GET).not.toHaveBeenCalled();

    await switchTab('visible');
    expect(api.GET).toHaveBeenCalledTimes(1);
    expect(appStore.updateAvailable).toBe(true);
  });

  test('a failed check is retried at the next tick', async () => {
    vi.mocked(api.GET).mockRejectedValueOnce(new TypeError('Failed to fetch'));
    serverVersion('app-new222.js');
    start();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES);
    expect(api.GET).toHaveBeenCalledTimes(1);
    expect(appStore.updateAvailable).toBe(false);

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES);
    expect(api.GET).toHaveBeenCalledTimes(2);
    expect(appStore.updateAvailable).toBe(true);
  });

  test('stops asking the server once a reload is on offer', async () => {
    serverVersion('app-new222.js');
    start();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES);
    expect(appStore.updateAvailable).toBe(true);

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES * 3);
    await switchTab('visible');
    expect(api.GET).toHaveBeenCalledTimes(1);
  });

  test('the function it returns stops the timer and the tab listener', async () => {
    serverVersion('app-new222.js');
    start();
    stop?.();

    await vi.advanceTimersByTimeAsync(FIVE_MINUTES * 2);
    await switchTab('visible');
    expect(api.GET).not.toHaveBeenCalled();
    expect(appStore.updateAvailable).toBe(false);
  });
});
