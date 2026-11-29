from django.db import models

from apps.billing.constants import ACTIVE_STATUSES, BillingCycle, SubscriptionStatus
from common.mixins import TimeStampModelMixin


class BillingCustomer(TimeStampModelMixin):
    """
    A Stripe customer attached to an Organization.

    Survives subscription cancellation so a resubscribing org reuses the same
    Stripe customer (and its saved payment methods).
    """

    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="billing_customer",
    )
    stripe_customer_id = models.CharField(max_length=64, unique=True, db_index=True)
    email = models.EmailField(blank=True, help_text="Mirror of the email Stripe knows for this customer.")

    def __str__(self):
        """Return a string representation of the customer."""
        return f"{self.organization.name} ({self.stripe_customer_id})"


class Subscription(TimeStampModelMixin):
    """
    Local mirror of the active Stripe subscription for an Organization.

    Stripe is the source of truth; this model stores the minimum needed to
    gate features and render the billing UI without round-tripping to Stripe
    on every request. The `raw` JSONField holds the last full Stripe payload
    for forensics — never read by app code.
    """

    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="subscription",
    )
    stripe_subscription_id = models.CharField(max_length=64, unique=True, db_index=True)
    plan_key = models.CharField(
        max_length=64,
        db_index=True,
        help_text="Matches BILLING_PLANS[*]['key']. Falls back gracefully if removed.",
    )
    billing_cycle = models.CharField(max_length=16, choices=BillingCycle.choices, default=BillingCycle.MONTHLY)
    status = models.CharField(max_length=32, choices=SubscriptionStatus.choices, db_index=True)
    quantity = models.PositiveIntegerField(default=1, help_text="Seat count for seat-based plans; 1 otherwise.")
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True, db_index=True)
    trial_end = models.DateTimeField(null=True, blank=True, db_index=True)
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)
    trial_ending_notified_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Set once the trial-ending notification has fired (idempotency guard).",
    )
    raw = models.JSONField(default=dict, blank=True, help_text="Last full Stripe payload — forensics only.")

    class Meta:
        indexes = [
            models.Index(fields=["status", "current_period_end"]),
            models.Index(fields=["status", "trial_end"]),
        ]

    def __str__(self):
        """Return a string representation of the subscription."""
        return f"{self.organization.name} / {self.plan_key} ({self.status})"

    @property
    def is_active(self) -> bool:
        """Status that should grant feature access."""
        return self.status in ACTIVE_STATUSES


class WebhookEvent(TimeStampModelMixin):
    """
    Idempotency record for Stripe webhook deliveries.

    Stripe retries failed webhooks with the same event ID. The handler tries
    to insert a row keyed on `stripe_event_id`; on IntegrityError it returns
    200 immediately (already processed).
    """

    stripe_event_id = models.CharField(max_length=64, unique=True, db_index=True)
    event_type = models.CharField(max_length=64)
    processed_at = models.DateTimeField(null=True, blank=True)
    failure_count = models.PositiveSmallIntegerField(
        default=0,
        help_text="Number of times the handler raised. Stops retrying past WEBHOOK_MAX_FAILURES.",
    )
    last_error = models.TextField(blank=True, help_text="Truncated exception message from the most recent failure.")

    def __str__(self):
        """Return a string representation of the webhook event."""
        return f"{self.event_type} ({self.stripe_event_id})"


class StripeCancellation(TimeStampModelMixin):
    """
    A deleted organization's Stripe customer, whose subscriptions and open Checkout sessions still have to be ended.

    Deleting an organization deletes its `BillingCustomer` and `Subscription`, so this row, written in the same
    transaction, is what's left to say Stripe must stop billing. It has no foreign key to the organization, which is
    gone. `apps.billing.services.run_stripe_cancellation` works it off and `process_stripe_cancellations` retries it
    until Stripe confirms, however long Stripe is down or billing is turned off. A subscription that shows up for the
    customer afterwards (a Checkout finished in another tab, a late webhook) opens it again.
    """

    stripe_customer_id = models.CharField(max_length=64, db_index=True)
    organization_id = models.PositiveBigIntegerField(help_text="The deleted organization's id, for the record.")
    organization_name = models.CharField(max_length=75, help_text="The deleted organization's name, for the record.")
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(db_index=True)
    last_error = models.TextField(blank=True, help_text="Truncated message from the most recent failed attempt.")
    completed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    def __str__(self):
        """Return a string representation of the cancellation."""
        state = "done" if self.completed_at else "pending"
        return f"{self.organization_name} ({self.stripe_customer_id}, {state})"
