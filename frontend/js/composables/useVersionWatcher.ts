import type { AppStore } from '@/stores/app';
import { api, unwrap } from '@/utils/api';

const POLL_INTERVAL_MS = 5 * 60 * 1000;

/**
 * Ask the server for its build every 5 minutes and whenever the tab is shown again. Every `/api/` response already names
 * the build in a header (see `onAppVersion` in `utils/api.ts`), so this covers pages that make few API calls, such as
 * the signed-out ones.
 */
export function startVersionWatcher(appStore: AppStore): () => void {
  async function check() {
    if (appStore.updateAvailable) return;
    try {
      const data = await unwrap(api.GET('/api/version/'));
      appStore.noteVersion(data.version);
    } catch {
      // Network blips shouldn't spam the console; next tick will retry.
    }
  }

  function onVisibility() {
    if (document.visibilityState === 'visible') check();
  }

  const timer = setInterval(check, POLL_INTERVAL_MS);
  document.addEventListener('visibilitychange', onVisibility);

  return () => {
    clearInterval(timer);
    document.removeEventListener('visibilitychange', onVisibility);
  };
}
