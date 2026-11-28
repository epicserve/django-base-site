import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils';
import { ApiError, api } from '@/utils/api';
import ImpersonateSearchView from './ImpersonateSearchView.vue';

vi.mock('@/utils/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/utils/api')>();
  return { ...actual, api: { GET: vi.fn() } };
});

const jim = {
  id: 7,
  email: 'jim.halpert@dundermifflin.example',
  username: 'jim.halpert@dundermifflin.example',
  full_name: 'Jim Halpert',
  avatar_url: null,
};

describe('ImpersonateSearchView', () => {
  let wrapper: VueWrapper | undefined;

  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    wrapper?.unmount();
    wrapper = undefined;
    vi.useRealTimers();
    vi.resetAllMocks();
  });

  async function search(q: string) {
    wrapper ??= mount(ImpersonateSearchView);
    await wrapper.find('input#search').setValue(q);
    await vi.advanceTimersByTimeAsync(250);
    await flushPromises();
    return wrapper;
  }

  test('lists the users the search finds', async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: [jim], response: new Response() });

    const page = await search('jim');

    expect(page.text()).toContain('Jim Halpert');
    expect(page.find('[role="alert"]').exists()).toBe(false);
  });

  test('says no users matched only when the search worked', async () => {
    vi.mocked(api.GET).mockResolvedValue({ data: [], response: new Response() });

    const page = await search('nobody');

    expect(page.text()).toContain('No users found matching "nobody"');
    expect(page.find('[role="alert"]').exists()).toBe(false);
  });

  test('says the search failed, not that nobody matched, when the server errors', async () => {
    vi.mocked(api.GET).mockRejectedValue(new ApiError(new Response(null, { status: 500 }), null));

    const page = await search('jim');

    expect(page.find('[role="alert"]').text()).toBe('Failed to search users.');
    expect(page.text()).not.toContain('No users found');
  });

  test("shows the server's message when it sends one", async () => {
    vi.mocked(api.GET).mockRejectedValue(new ApiError(new Response(null, { status: 403 }), { detail: 'Forbidden' }));

    const page = await search('jim');

    expect(page.find('[role="alert"]').text()).toBe('Forbidden');
  });

  test('says the search failed when the request never reaches the server', async () => {
    vi.mocked(api.GET).mockRejectedValue(new TypeError('Failed to fetch'));

    const page = await search('jim');

    expect(page.find('[role="alert"]').text()).toBe('Failed to search users.');
    expect(page.text()).not.toContain('No users found');
  });

  test('clears the failure once a later search works', async () => {
    vi.mocked(api.GET).mockRejectedValueOnce(new ApiError(new Response(null, { status: 500 }), null));
    await search('jim');
    vi.mocked(api.GET).mockResolvedValue({ data: [jim], response: new Response() });

    const page = await search('jim.');

    expect(page.find('[role="alert"]').exists()).toBe(false);
    expect(page.text()).toContain('Jim Halpert');
  });

  test('clears the failure when the search box is emptied', async () => {
    vi.mocked(api.GET).mockRejectedValue(new ApiError(new Response(null, { status: 500 }), null));
    await search('jim');

    const page = await search('');

    expect(page.find('[role="alert"]').exists()).toBe(false);
  });
});
