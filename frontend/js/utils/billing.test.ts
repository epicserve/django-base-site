import { describe, expect, test } from 'vitest';
import type { BillingSummary } from '@/stores/app';
import { hasLiveSubscription } from './billing';

function summary(fields: Partial<BillingSummary>): BillingSummary {
  return {
    enabled: true,
    publishable_key: '',
    plan: { key: 'free', name: 'Free' },
    status: null,
    billing_cycle: null,
    trial_end: null,
    cancel_at_period_end: false,
    features: {},
    ...fields,
  };
}

describe('hasLiveSubscription', () => {
  test('is false for the free plan an organization that never subscribed is on', () => {
    expect(hasLiveSubscription(summary({ status: null }))).toBe(false);
  });

  test.each(['active', 'trialing', 'past_due', 'unpaid', 'incomplete'])('is true while %s', (status) => {
    expect(hasLiveSubscription(summary({ plan: { key: 'pro', name: 'Pro' }, status }))).toBe(true);
  });

  test.each(['canceled', 'incomplete_expired'])('is false once %s', (status) => {
    expect(hasLiveSubscription(summary({ plan: { key: 'pro', name: 'Pro' }, status }))).toBe(false);
  });

  test('is false with billing off', () => {
    expect(hasLiveSubscription(summary({ enabled: false, status: 'active' }))).toBe(false);
  });
});
