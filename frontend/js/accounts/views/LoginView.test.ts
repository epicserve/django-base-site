import { afterEach, describe, expect, test } from 'vitest';
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils';
import { createMemoryHistory, createRouter } from 'vue-router';
import { initAppStore } from '@/stores/app';
import LoginView from './LoginView.vue';

describe('LoginView', () => {
  let wrapper: VueWrapper | undefined;

  afterEach(() => {
    wrapper?.unmount();
  });

  async function openLogin(signupOpen: boolean) {
    initAppStore().signupOpen = signupOpen;
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/accounts/login/', name: 'login', component: LoginView },
        { path: '/accounts/signup/', name: 'signup', component: { template: '<div />' } },
        { path: '/accounts/password/reset/', name: 'password-reset', component: { template: '<div />' } },
      ],
    });
    await router.push('/accounts/login/');
    wrapper = mount(LoginView, { global: { plugins: [router] } });
    await flushPromises();
    return wrapper;
  }

  test('links to the sign-up page while sign-up is open', async () => {
    const page = await openLogin(true);

    const link = page.findAll('a').find((a) => a.text() === 'Create an Account');
    expect(link?.attributes('href')).toBe('/accounts/signup/');
    expect(page.text()).toContain('Not a member?');
  });

  test("doesn't offer to create an account while sign-up is closed", async () => {
    // The link led to "Sign up is currently closed.".
    const page = await openLogin(false);

    expect(page.findAll('a').map((a) => a.text())).not.toContain('Create an Account');
    expect(page.text()).not.toContain('Not a member?');
    // The rest of the page is still there.
    expect(page.find('h1').text()).toBe('Sign In');
  });
});
