import type { BillingSummary } from '@/stores/app';

// Subscription statuses that no longer bill (`ENDED_STRIPE_STATUSES` in apps/billing/services.py).
const ENDED_STATUSES: ReadonlySet<string> = new Set(['canceled', 'incomplete_expired']);

/**
 * Whether the organization has a subscription that still bills. A plan alone doesn't mean one: an organization that
 * never subscribed is on the free plan, with no status.
 */
export function hasLiveSubscription(billing: BillingSummary): boolean {
  return billing.enabled && billing.status !== null && !ENDED_STATUSES.has(billing.status);
}
