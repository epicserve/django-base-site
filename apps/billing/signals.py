"""
Billing-side signal handlers.

Per-seat sync: when members are added/removed from an organization, defer a
Stripe quantity update to after the surrounding DB transaction commits. The
deferred call re-fetches the org by id (the in-memory instance may be stale)
and no-ops when the org has no seat-based subscription.

Customer email sync: when an Organization is saved (e.g. the owner updates
`billing_email`), defer a Stripe customer email update. No-ops when the org
has no Stripe customer yet.
"""

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_delete
from django.dispatch import receiver

from apps.organizations.models import Organization, OrganizationMember


@receiver(post_save, sender=OrganizationMember, dispatch_uid="billing.seat_sync_post_save")
@receiver(post_delete, sender=OrganizationMember, dispatch_uid="billing.seat_sync_post_delete")
def _seat_sync(sender, instance, **kwargs):
    if not getattr(settings, "BILLING_ENABLED", False):
        return
    org_id = instance.organization_id
    if not org_id:
        return

    def _run():
        from apps.billing.services import sync_seat_quantity_by_id

        sync_seat_quantity_by_id(org_id)

    transaction.on_commit(_run)


@receiver(post_save, sender=Organization, dispatch_uid="billing.customer_email_sync")
def _customer_email_sync(sender, instance, **kwargs):
    if not getattr(settings, "BILLING_ENABLED", False):
        return
    org_id = instance.pk
    if not org_id:
        return

    def _run():
        from apps.billing.services import sync_customer_email_by_id

        sync_customer_email_by_id(org_id)

    transaction.on_commit(_run)


@receiver(pre_delete, sender=Organization, dispatch_uid="billing.cancel_subscription_on_org_delete")
def _cancel_subscription_on_org_delete(sender, instance, **kwargs):
    """
    Record that a deleted organization's Stripe customer must stop being billed.

    The delete cascades to `BillingCustomer` and `Subscription`, so without this Stripe would keep charging for an
    organization nobody can reach. It runs before the cascade, while the customer row exists, and inside the delete's
    transaction. It runs with billing off too (see `record_stripe_cancellation`).
    """
    from apps.billing.services import record_stripe_cancellation

    record_stripe_cancellation(instance)
