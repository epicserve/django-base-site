import { afterEach, describe, expect, test, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { createMemoryHistory, createRouter } from 'vue-router';
import { initAppStore } from '@/stores/app';
import { ApiError } from '@/utils/api';
import EmailConfirmView from './EmailConfirmView.vue';
import { authApi } from '../api';

vi.mock('../api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api')>();
  return { ...actual, authApi: { ...actual.authApi, verifyEmail: vi.fn() } };
});

const signedInUser = {
  id: 1,
  email: 'michael.scott@dundermifflin.com',
  username: 'michael.scott',
  first_name: 'Michael',
  last_name: 'Scott',
  avatar_url: null,
  timezone: 'America/Chicago',
  timezone_display: 'Central Time',
  is_staff: false,
  is_superuser: false,
  is_hijacked: false,
  impersonation_banner_hidden: false,
  organizations: [],
};

async function openConfirm(isAuthenticated: boolean, key = 'test-key') {
  const store = initAppStore();
  store.setUser(isAuthenticated ? signedInUser : null);
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/accounts/confirm-email/:key/', name: 'confirm-email', component: EmailConfirmView },
      { path: '/accounts/email/', name: 'account-email', component: { template: '<div />' } },
      { path: '/accounts/login/', name: 'login', component: { template: '<div />' } },
    ],
  });
  await router.push(`/accounts/confirm-email/${key}/`);
  const wrapper = mount(EmailConfirmView, {
    global: {
      plugins: [router],
      stubs: { AuthLayout: { template: '<div><slot /></div>' } },
    },
  });
  await flushPromises();
  return wrapper;
}

describe('EmailConfirmView', () => {
  afterEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
  });

  test('links back to email settings when already signed in', async () => {
    vi.mocked(authApi.verifyEmail).mockResolvedValue({
      status: 200,
      data: {
        methods: [],
        user: { display: 'Michael Scott', has_usable_password: true, username: 'michael.scott' },
      },
      meta: { is_authenticated: true },
    });
    const wrapper = await openConfirm(true, 'signed-in-key');

    expect(wrapper.text()).toContain('Your email address has been confirmed.');
    expect(wrapper.text()).not.toContain('You can now sign in.');
    const link = wrapper.get('a');
    expect(link.text()).toBe('Back to Email Settings');
    expect(link.attributes('href')).toBe('/accounts/email/');
  });

  test('links to sign in when signed out', async () => {
    vi.mocked(authApi.verifyEmail).mockRejectedValue(
      new ApiError(new Response(null, { status: 401 }), {
        status: 401,
        data: { flows: [] },
        meta: { is_authenticated: false },
      }),
    );
    const wrapper = await openConfirm(false, 'signed-out-key');

    expect(wrapper.text()).toContain('Your email address has been confirmed. You can now sign in.');
    const link = wrapper.get('a');
    expect(link.text()).toBe('Sign In');
    expect(link.attributes('href')).toBe('/accounts/login/');
  });

  test('links back to email settings on invalid link when signed in', async () => {
    vi.mocked(authApi.verifyEmail).mockRejectedValue(
      new ApiError(new Response(null, { status: 400 }), {
        status: 400,
        errors: [{ message: 'Invalid or expired key.' }],
      }),
    );
    const wrapper = await openConfirm(true, 'expired-key');

    expect(wrapper.text()).toContain('Link No Longer Valid');
    const link = wrapper.get('a');
    expect(link.text()).toBe('Back to Email Settings');
    expect(link.attributes('href')).toBe('/accounts/email/');
  });
});
