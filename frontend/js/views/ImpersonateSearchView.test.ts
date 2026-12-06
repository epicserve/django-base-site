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
  first_name: 'Jim',
  last_name: 'Halpert',
  full_name: 'Jim Halpert',
  avatar_url: null,
};

const pam = {
  id: 8,
  email: 'pam.beesly@dundermifflin.example',
  username: 'pam.beesly@dundermifflin.example',
  first_name: 'Pam',
  last_name: 'Beesly',
  full_name: 'Pam Beesly',
  avatar_url: null,
};

function paged(results: (typeof jim)[], { count = results.length, page = 1, numPages = 1, pageSize = 20 } = {}) {
  return {
    data: {
      count,
      current_page_num: page,
      default_ordering: '',
      next: page < numPages ? `?page=${page + 1}` : null,
      num_pages: numPages,
      ordering: '',
      page_size: pageSize,
      previous: page > 1 ? `?page=${page - 1}` : null,
      results,
    },
    response: new Response(),
  };
}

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
    vi.mocked(api.GET).mockResolvedValue(paged([jim]));

    const page = await search('jim');

    expect(page.text()).toContain('Jim Halpert');
    expect(page.text()).toContain('1–1 of 1');
    expect(page.text()).toContain('Page 1 of 1');
    expect(page.find('[role="alert"]').exists()).toBe(false);
  });

  test('paginates through multiple pages of search results', async () => {
    vi.mocked(api.GET)
      .mockResolvedValueOnce(paged([jim], { count: 25, page: 1, numPages: 2, pageSize: 20 }))
      .mockResolvedValueOnce(paged([pam], { count: 25, page: 2, numPages: 2, pageSize: 20 }))
      .mockResolvedValueOnce(paged([jim], { count: 25, page: 1, numPages: 2, pageSize: 20 }));

    const page = await search('dunder');

    expect(page.text()).toContain('Jim Halpert');
    expect(page.text()).toContain('1–20 of 25');
    expect(page.text()).toContain('Page 1 of 2');
    const prev = page.find('button[aria-label="Previous Page"]');
    const next = page.find('button[aria-label="Next Page"]');
    expect(prev.attributes('disabled')).toBeDefined();
    expect(next.attributes('disabled')).toBeUndefined();

    await next.trigger('click');
    await flushPromises();

    expect(api.GET).toHaveBeenLastCalledWith('/api/users/impersonate-search/', {
      params: { query: { q: 'dunder', page: 2 } },
    });
    expect(page.text()).toContain('Pam Beesly');
    expect(page.text()).toContain('21–25 of 25');
    expect(page.text()).toContain('Page 2 of 2');
    expect(prev.attributes('disabled')).toBeUndefined();
    expect(next.attributes('disabled')).toBeDefined();

    await prev.trigger('click');
    await flushPromises();

    expect(api.GET).toHaveBeenLastCalledWith('/api/users/impersonate-search/', {
      params: { query: { q: 'dunder', page: 1 } },
    });
    expect(page.text()).toContain('Jim Halpert');
  });

  test('resets back to page 1 when the search query changes', async () => {
    vi.mocked(api.GET)
      .mockResolvedValueOnce(paged([jim], { count: 25, page: 1, numPages: 2, pageSize: 20 }))
      .mockResolvedValueOnce(paged([pam], { count: 25, page: 2, numPages: 2, pageSize: 20 }))
      .mockResolvedValueOnce(paged([jim], { count: 1, page: 1, numPages: 1, pageSize: 20 }));

    const page = await search('dunder');
    await page.find('button[aria-label="Next Page"]').trigger('click');
    await flushPromises();
    expect(page.text()).toContain('Page 2 of 2');

    await search('jim');

    expect(api.GET).toHaveBeenLastCalledWith('/api/users/impersonate-search/', {
      params: { query: { q: 'jim', page: 1 } },
    });
    expect(page.text()).toContain('Page 1 of 1');
  });

  test('says no users matched only when the search worked', async () => {
    vi.mocked(api.GET).mockResolvedValue(paged([]));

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
    vi.mocked(api.GET).mockResolvedValue(paged([jim]));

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
