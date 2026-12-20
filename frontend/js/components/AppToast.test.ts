import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils';
import { clearWaitingToasts, showToast } from '@/composables/useToast';
import AppToast from './AppToast.vue';

describe('AppToast', () => {
  let wrapper: VueWrapper | undefined;

  beforeEach(() => {
    vi.useFakeTimers();
    wrapper = mount(AppToast, { attachTo: document.body });
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
    clearWaitingToasts();
    vi.useRealTimers();
  });

  function toasts() {
    return [...document.querySelectorAll('li.toast-root')];
  }

  function button(name: string) {
    return [...document.querySelectorAll<HTMLButtonElement>('li.toast-root button')].find(
      (b) => (b.getAttribute('aria-label') ?? b.textContent?.trim()) === name,
    );
  }

  test('a toast closes by itself after 4 seconds', async () => {
    showToast('Team created.');
    await flushPromises();
    expect(toasts().map((t) => t.textContent?.trim())).toEqual(['Team created.']);

    await vi.advanceTimersByTimeAsync(3999);
    expect(toasts()[0]?.getAttribute('data-state')).toBe('open');

    await vi.advanceTimersByTimeAsync(1);
    expect(toasts()).toEqual([]);
  });

  test('a toast with an infinite duration stays until it is closed', async () => {
    showToast('A new version is available.', 'info', { duration: Infinity });
    await flushPromises();

    await vi.advanceTimersByTimeAsync(60 * 60 * 1000);
    expect(toasts()[0]?.getAttribute('data-state')).toBe('open');

    const close = button('Close');
    expect(close?.classList.contains('opacity-100')).toBe(true);
    expect(close?.hasAttribute('data-reka-toast-announce-exclude')).toBe(true);

    close?.click();
    await flushPromises();
    expect(toasts()).toEqual([]);
  });

  test('its action button runs the action and closes the toast', async () => {
    const onClick = vi.fn();
    showToast('A new version is available.', 'info', {
      duration: Infinity,
      action: { label: 'Reload', altText: 'Reload the page to get the new version.', onClick },
    });
    await flushPromises();
    expect(toasts()[0]?.getAttribute('data-state')).toBe('open');

    const reload = button('Reload');
    expect(reload).toBeDefined();
    reload?.click();
    await flushPromises();

    expect(onClick).toHaveBeenCalledTimes(1);
    expect(toasts()).toEqual([]);
  });

  test('a toast shown before AppToast mounts appears once it does', async () => {
    wrapper?.unmount();
    showToast('Shown before mounting.');
    await flushPromises();
    expect(toasts()).toEqual([]);

    wrapper = mount(AppToast, { attachTo: document.body });
    await flushPromises();
    expect(toasts().map((t) => t.textContent?.trim())).toEqual(['Shown before mounting.']);
  });

  test('a toast without an action has only its Close button', async () => {
    showToast('Team created.');
    await flushPromises();

    const buttons = [...document.querySelectorAll('li.toast-root button')];
    expect(buttons.map((b) => b.getAttribute('aria-label'))).toEqual(['Close']);
    expect(buttons[0]?.classList.contains('opacity-0')).toBe(true);
  });
});
