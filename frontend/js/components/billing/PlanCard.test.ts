import { afterEach, describe, expect, test } from 'vitest';
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils';
import { createMemoryHistory, createRouter } from 'vue-router';
import { initAppStore } from '@/stores/app';
import type { Plan } from '@/composables/useBilling';
import PlanCard from './PlanCard.vue';

function makePlan(overrides: Partial<Plan> = {}): Plan {
  return {
    key: 'pro',
    name: 'Pro',
    description: '',
    monthly_price_id: 'price_monthly',
    annual_price_id: 'price_annual',
    monthly_price_cents: 2900,
    annual_price_cents: 29000,
    currency: 'usd',
    trial_days: 0,
    seat_based: false,
    is_free: false,
    is_default: false,
    is_highlighted: false,
    features: {},
    ...overrides,
  };
}

describe('PlanCard, signed out', () => {
  let wrapper: VueWrapper | undefined;

  afterEach(() => {
    wrapper?.unmount();
  });

  async function openCard(signupOpen: boolean, plan: Plan) {
    const appStore = initAppStore();
    appStore.clearUser();
    appStore.signupOpen = signupOpen;
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/pricing/', name: 'pricing', component: { template: '<div />' } },
        { path: '/accounts/login/', name: 'login', component: { template: '<div />' } },
        { path: '/accounts/signup/', name: 'signup', component: { template: '<div />' } },
      ],
    });
    await router.push('/pricing/');
    wrapper = mount(PlanCard, { props: { plan, billingCycle: 'monthly' }, global: { plugins: [router] } });
    await flushPromises();
    const button = wrapper.get('button');
    return { button, router };
  }

  async function clickCta(
    button: Awaited<ReturnType<typeof openCard>>['button'],
    router: Awaited<ReturnType<typeof openCard>>['router'],
  ) {
    await button.trigger('click');
    await flushPromises();
    return router.currentRoute.value;
  }

  test('sends a paid plan to sign-up while sign-up is open', async () => {
    const { button, router } = await openCard(true, makePlan());

    expect(button.text()).toBe('Sign Up');
    const route = await clickCta(button, router);
    expect(route.name).toBe('signup');
    expect(route.query).toEqual({ next: '/pricing/' });
  });

  test('sends the free plan to sign-up while sign-up is open', async () => {
    const { button, router } = await openCard(true, makePlan({ key: 'free', name: 'Free', is_free: true }));

    expect(button.text()).toBe('Get Started');
    expect((await clickCta(button, router)).name).toBe('signup');
  });

  for (const isFree of [false, true]) {
    test(`sends the ${isFree ? 'free' : 'paid'} plan to sign-in while sign-up is closed`, async () => {
      // "Sign Up" / "Get Started" led to "Sign up is currently closed.", a dead end.
      const { button, router } = await openCard(false, makePlan({ is_free: isFree }));

      expect(button.text()).toBe('Sign In');
      const route = await clickCta(button, router);
      expect(route.name).toBe('login');
      expect(route.query).toEqual({ next: '/pricing/' });
    });
  }
});
