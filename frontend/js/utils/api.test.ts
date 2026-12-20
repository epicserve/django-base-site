import { afterEach, describe, expect, test, vi } from 'vitest';
import { getAllResults, type Page } from './api';

function pages<Item>(...all: Item[][]): (page: number) => Promise<Page<Item>> {
  return async (page) => ({
    results: all[page - 1] ?? [],
    next: page < all.length ? `/api/teams/?page=${page + 1}` : null,
  });
}

describe('getAllResults', () => {
  test('follows every page and keeps their order', async () => {
    const requested: number[] = [];
    const fetchPage = pages(['Sales', 'Accounting'], ['Warehouse'], ['Annex']);

    const results = await getAllResults((page) => {
      requested.push(page);
      return fetchPage(page);
    });

    expect(results).toEqual(['Sales', 'Accounting', 'Warehouse', 'Annex']);
    expect(requested).toEqual([1, 2, 3]);
  });

  test('stops after one page when there is no next page', async () => {
    const requested: number[] = [];

    const results = await getAllResults((page) => {
      requested.push(page);
      return Promise.resolve({ results: ['Sales'], next: undefined });
    });

    expect(results).toEqual(['Sales']);
    expect(requested).toEqual([1]);
  });

  test('returns nothing for an empty list', async () => {
    expect(await getAllResults(pages<string>([]))).toEqual([]);
  });
});

describe('data-api-pending', () => {
  // openapi-fetch takes `globalThis.fetch` when the client is made, so stub it before importing `./api`.
  async function apiWithFetch(fetch: (request: Request) => Promise<Response>) {
    vi.resetModules();
    vi.stubGlobal('fetch', fetch);
    return import('./api');
  }

  const pending = () => document.documentElement.dataset.apiPending;

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  test('counts calls until each has settled', async () => {
    const responses: ((response: Response) => void)[] = [];
    const { api } = await apiWithFetch(() => new Promise((resolve) => responses.push(resolve)));
    expect(pending()).toBe('0');

    const first = api.GET('/api/app-context/');
    const second = api.GET('/api/version/');
    expect(pending()).toBe('2');

    await vi.waitFor(() => expect(responses).toHaveLength(2));
    responses[0](Response.json({}));
    await first;
    expect(pending()).toBe('1');

    responses[1](Response.json({}));
    await second;
    expect(pending()).toBe('0');
  });

  test('a 401 settles after the unauthorized handler has run', async () => {
    const { api, onUnauthorized } = await apiWithFetch(async () => new Response(null, { status: 401 }));
    const pendingWhenHandled: (string | undefined)[] = [];
    onUnauthorized(() => pendingWhenHandled.push(pending()));

    await expect(api.GET('/api/app-context/')).rejects.toThrow('HTTP 401');

    expect(pendingWhenHandled).toEqual(['1']);
    expect(pending()).toBe('0');
  });

  test('a call that never reaches the server settles too', async () => {
    const { api } = await apiWithFetch(() => Promise.reject(new TypeError('Failed to fetch')));

    await expect(api.GET('/api/app-context/')).rejects.toThrow('Failed to fetch');

    expect(pending()).toBe('0');
  });
});

describe('onAppVersion', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  async function apiAnswering(response: () => Response) {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => response()),
    );
    vi.resetModules();
    const module = await import('./api'),
      versions: string[] = [];
    module.onAppVersion((version) => versions.push(version));
    return { api: module.api, versions };
  }

  test('hands on the build named in a response', async () => {
    const { api, versions } = await apiAnswering(
      () => new Response('{}', { headers: { 'X-App-Version': 'app-NEWBUILD.js' } }),
    );

    await api.GET('/api/app-context/');

    expect(versions).toEqual(['app-NEWBUILD.js']);
  });

  test('hands it on from a failed call too', async () => {
    const { api, versions } = await apiAnswering(
      () => new Response(null, { status: 403, headers: { 'X-App-Version': 'app-NEWBUILD.js' } }),
    );

    await expect(api.GET('/api/app-context/')).rejects.toThrow('HTTP 403');

    expect(versions).toEqual(['app-NEWBUILD.js']);
  });

  test('does nothing for a response without the header', async () => {
    const { api, versions } = await apiAnswering(() => new Response('{}'));

    await api.GET('/api/app-context/');

    expect(versions).toEqual([]);
  });
});
