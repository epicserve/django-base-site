import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils';
import { createMemoryHistory, createRouter } from 'vue-router';
import { clearWaitingToasts } from '@/composables/useToast';
import { initAppStore, type AppStore } from '@/stores/app';
import App from './App.vue';

const UPDATE_TEXT = 'A new version is available.';

describe('App update toast', () => {
  let wrapper: VueWrapper | undefined;
  let appStore: AppStore;

  beforeEach(() => {
    appStore = initAppStore();
    appStore.loading = false;
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
    clearWaitingToasts();
    vi.restoreAllMocks();
  });

  async function mountApp() {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/', name: 'home', component: { template: '<p>Home page</p>' } }],
    });
    await router.push('/');
    wrapper = mount(App, {
      attachTo: document.body,
      global: {
        plugins: [router],
        // AppLayout loads notifications and the user menu; the toast sits outside it.
        stubs: { AppLayout: { template: '<div><slot /></div>' } },
      },
    });
    await flushPromises();
    return wrapper;
  }

  function updateToasts() {
    return [...document.querySelectorAll('li.toast-root')].filter((t) => t.textContent?.includes(UPDATE_TEXT));
  }

  function reloadButton() {
    return [...document.querySelectorAll<HTMLButtonElement>('li.toast-root button')].find(
      (b) => b.textContent?.trim() === 'Reload',
    );
  }

  test('is not shown while the page runs the latest build', async () => {
    await mountApp();

    expect(document.body.textContent).toContain('Home page');
    expect(updateToasts()).toEqual([]);
    expect(reloadButton()).toBeUndefined();
  });

  test('appears when the watcher finds a new build, signed in or out', async () => {
    for (const signedIn of [false, true]) {
      appStore.updateAvailable = false;
      appStore.user = signedIn
        ? {
            id: 1,
            email: 'leslie.knope@pawnee.example',
            username: 'leslie.knope',
            first_name: 'Leslie',
            last_name: 'Knope',
            avatar_url: null,
            timezone: 'America/Indiana/Indianapolis',
            timezone_display: 'Eastern Time',
            is_staff: false,
            is_superuser: false,
            is_hijacked: false,
            impersonation_banner_hidden: false,
            organizations: [],
          }
        : null;
      await mountApp();
      expect(updateToasts()).toEqual([]);

      appStore.updateAvailable = true;
      await flushPromises();

      expect(updateToasts()).toHaveLength(1);
      expect(reloadButton()).toBeDefined();
      expect(document.body.textContent).toContain('Home page');
      wrapper?.unmount();
      wrapper = undefined;
    }
  });

  test('stays open, without closing itself like other toasts', async () => {
    vi.useFakeTimers();
    try {
      appStore.updateAvailable = true;
      await mountApp();

      await vi.advanceTimersByTimeAsync(60 * 60 * 1000);
      expect(updateToasts()[0]?.getAttribute('data-state')).toBe('open');
    } finally {
      vi.useRealTimers();
    }
  });

  test('Reload loads the page again', async () => {
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {});
    appStore.updateAvailable = true;
    await mountApp();

    const button = reloadButton();
    expect(button).toBeDefined();
    expect(reload).not.toHaveBeenCalled();

    button?.click();
    await flushPromises();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  test('a new build found while the app context is still loading shows once it has loaded', async () => {
    appStore.loading = true;
    appStore.updateAvailable = true;
    await mountApp();

    expect(document.body.textContent).toContain('Loading...');
    expect(updateToasts()).toHaveLength(1);

    appStore.loading = false;
    await flushPromises();
    expect(document.body.textContent).toContain('Home page');
    expect(updateToasts()).toHaveLength(1);
  });
});
