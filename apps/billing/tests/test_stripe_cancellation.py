"""
Ending a deleted organization's Stripe billing.

Deleting an organization deletes its `BillingCustomer` and `Subscription`, so the delete records a
`StripeCancellation` in its own transaction, and the work is retried until Stripe confirms. Nothing here talks to
Stripe: `FakeStripe` stands in for the module `_stripe()` returns and records the calls made to it.
"""

import json
from datetime import timedelta
from types import SimpleNamespace

from django.core import mail
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

import pytest
import stripe
from kombu.exceptions import OperationalError

from apps.accounts.recipes import make_user
from apps.billing.models import StripeCancellation
from apps.billing.recipes import BILLING_SETTINGS, make_customer, make_stripe_cancellation, make_subscription
from apps.billing.services import CANCELLATION_MAX_BACKOFF, run_stripe_cancellation, sync_subscription_from_stripe
from apps.billing.tasks import process_stripe_cancellations
from apps.organizations.models import Organization
from apps.organizations.recipes import make_member, make_org
from testing import BaseTest


class _Page:
    def __init__(self, items):
        self._items = items

    def auto_paging_iter(self):
        return iter(self._items)


class FakeStripe:
    """The parts of the `stripe` module a cancellation uses, with the customer's sessions and subscriptions."""

    StripeError = stripe.StripeError
    InvalidRequestError = stripe.InvalidRequestError

    def __init__(self, *, sessions=(), subscriptions=(), error=None):
        self.calls = []
        self.error = error
        fake = self

        def list_sessions(*, customer, status, limit):
            fake._call("list_sessions", customer)
            return _Page([{"id": session_id} for session_id in sessions])

        def list_subscriptions(*, customer, status, limit):
            fake._call("list_subscriptions", customer)
            return _Page([{"id": sub_id, "status": sub_status} for sub_id, sub_status in subscriptions])

        self.checkout = SimpleNamespace(
            Session=SimpleNamespace(list=list_sessions, expire=lambda session_id: fake._call("expire", session_id))
        )
        self.Subscription = SimpleNamespace(list=list_subscriptions, cancel=lambda sub_id: fake._call("cancel", sub_id))

    def _call(self, name, arg):
        self.calls.append((name, arg))
        if self.error is not None:
            raise self.error


@override_settings(**BILLING_SETTINGS)
class TestDeletingAnOrganizationRecordsTheCancellation(BaseTest):
    """Acme has a Stripe customer with an active subscription; Initech never had a customer."""

    @classmethod
    def setUpTestData(cls):
        cls.acme = make_org(make_user("owner@acme.example"), name="Acme", slug="acme")
        make_customer(cls.acme, stripe_customer_id="cus_acme")
        make_subscription(cls.acme, stripe_subscription_id="sub_acme")
        cls.initech = make_org(make_user("owner@initech.example"), name="Initech", slug="initech")

    @pytest.fixture(autouse=True)
    def _pytest_fixtures(self, monkeypatch):
        self.queued = []
        monkeypatch.setattr("apps.billing.tasks.cancel_customer_subscriptions.delay", self.queued.append)

    def test_it_is_recorded_with_the_delete_and_queued_only_after_the_commit(self):
        with self.captureOnCommitCallbacks() as callbacks:
            self.acme.delete()

        cancellation = StripeCancellation.objects.get()
        assert (cancellation.stripe_customer_id, cancellation.organization_name) == ("cus_acme", "Acme")
        assert cancellation.completed_at is None
        assert self.queued == []

        for callback in callbacks:
            callback()

        assert self.queued == [cancellation.pk]

    def test_a_rolled_back_delete_records_and_queues_nothing(self):
        acme_pk = self.acme.pk  # delete() clears it on the instance
        with self.captureOnCommitCallbacks(execute=True), pytest.raises(RuntimeError), transaction.atomic():
            self.acme.delete()
            raise RuntimeError("the delete fails after the cascade")

        assert Organization.objects.filter(pk=acme_pk).exists()
        assert not StripeCancellation.objects.exists()
        assert self.queued == []

    def test_an_organization_that_never_had_a_customer_records_nothing(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.initech.delete()

        assert not StripeCancellation.objects.exists()
        assert self.queued == []

    @override_settings(BILLING_ENABLED=False)
    def test_with_billing_off_it_is_recorded_for_later_but_not_queued(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.acme.delete()

        assert StripeCancellation.objects.get().stripe_customer_id == "cus_acme"
        assert self.queued == []


@override_settings(**BILLING_SETTINGS)
class TestDeletingWhenTheBrokerIsDown(BaseTest):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("owner@acme.example")
        cls.acme = make_org(cls.owner, name="Acme", slug="acme")
        make_member(cls.acme, make_user("dwight@acme.example"))
        make_customer(cls.acme, stripe_customer_id="cus_acme")
        make_subscription(cls.acme)

    @pytest.fixture(autouse=True)
    def _pytest_fixtures(self, monkeypatch):
        def broker_down(*args):
            raise OperationalError("Redis is down")

        monkeypatch.setattr("apps.billing.tasks.cancel_customer_subscriptions.delay", broker_down)

    def test_the_delete_finishes_and_the_cancellation_waits_for_the_sweep(self):
        self.sign_in(self.owner, self.acme)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                "/api/organization-settings/delete/",
                data=json.dumps({"confirmation": "delete acme and all its data"}),
                content_type="application/json",
            )

        assert response.status_code == 200
        assert StripeCancellation.objects.get().completed_at is None
        assert [message.to[0].split("<")[-1] for message in mail.outbox] == ["dwight@acme.example>"]
        assert "organization_data" not in self.client.session


@override_settings(**BILLING_SETTINGS)
class TestRunStripeCancellation(BaseTest):
    @classmethod
    def setUpTestData(cls):
        cls.cancellation = make_stripe_cancellation("cus_gone")

    @pytest.fixture(autouse=True)
    def _pytest_fixtures(self, monkeypatch):
        self.monkeypatch = monkeypatch

    def _use(self, fake):
        self.monkeypatch.setattr("apps.billing.services._stripe", lambda: fake)
        return fake

    def test_expires_open_checkouts_then_cancels_every_subscription_that_still_bills(self):
        fake = self._use(
            FakeStripe(
                sessions=["cs_open"],
                subscriptions=[("sub_active", "active"), ("sub_ended", "canceled"), ("sub_past_due", "past_due")],
            )
        )

        assert run_stripe_cancellation(self.cancellation.pk) is True

        assert fake.calls == [
            ("list_sessions", "cus_gone"),
            ("expire", "cs_open"),
            ("list_subscriptions", "cus_gone"),
            ("cancel", "sub_active"),
            ("cancel", "sub_past_due"),
        ]
        self.cancellation.refresh_from_db()
        assert self.cancellation.completed_at is not None
        assert self.cancellation.attempts == 1

    def test_a_stripe_error_leaves_it_pending_with_a_backoff_however_many_times_it_failed(self):
        StripeCancellation.objects.filter(pk=self.cancellation.pk).update(attempts=40)
        self._use(FakeStripe(error=stripe.APIConnectionError("Stripe is down")))

        assert run_stripe_cancellation(self.cancellation.pk) is False

        self.cancellation.refresh_from_db()
        assert self.cancellation.completed_at is None
        assert self.cancellation.attempts == 41
        assert "Stripe is down" in self.cancellation.last_error
        wait = self.cancellation.next_attempt_at - timezone.now()
        assert CANCELLATION_MAX_BACKOFF - timedelta(minutes=1) < wait <= CANCELLATION_MAX_BACKOFF

    def test_a_failing_checkout_step_still_cancels_the_subscriptions_and_stays_pending(self):
        fake = self._use(FakeStripe(subscriptions=[("sub_active", "active")]))

        def sessions_down(**kwargs):
            fake.calls.append(("list_sessions", kwargs["customer"]))
            raise stripe.APIConnectionError("Checkout is down")

        fake.checkout.Session.list = sessions_down

        assert run_stripe_cancellation(self.cancellation.pk) is False

        assert ("cancel", "sub_active") in fake.calls
        self.cancellation.refresh_from_db()
        assert self.cancellation.completed_at is None
        assert "Checkout is down" in self.cancellation.last_error

    def test_a_customer_stripe_no_longer_has_is_done(self):
        missing = stripe.InvalidRequestError("No such customer", "customer", code="resource_missing")
        self._use(FakeStripe(error=missing))

        assert run_stripe_cancellation(self.cancellation.pk) is True

    def test_another_invalid_request_is_retried(self):
        self._use(FakeStripe(error=stripe.InvalidRequestError("Bad request", "customer", code="parameter_invalid")))

        assert run_stripe_cancellation(self.cancellation.pk) is False

    def test_a_finished_one_is_not_run_again(self):
        StripeCancellation.objects.filter(pk=self.cancellation.pk).update(completed_at=timezone.now())
        fake = self._use(FakeStripe())

        assert run_stripe_cancellation(self.cancellation.pk) is False
        assert fake.calls == []

    @override_settings(BILLING_ENABLED=False)
    def test_nothing_runs_with_billing_off(self):
        fake = self._use(FakeStripe())

        assert run_stripe_cancellation(self.cancellation.pk) is False
        assert fake.calls == []


@override_settings(**BILLING_SETTINGS)
class TestProcessStripeCancellations(BaseTest):
    """The sweep that runs what was never queued, failed, or waited while billing was off."""

    @classmethod
    def setUpTestData(cls):
        cls.due = make_stripe_cancellation("cus_due")
        cls.later = make_stripe_cancellation("cus_later", next_attempt_at=timezone.now() + timedelta(hours=1))
        cls.done = make_stripe_cancellation("cus_done", completed_at=timezone.now())

    @pytest.fixture(autouse=True)
    def _pytest_fixtures(self, monkeypatch):
        self.fake = FakeStripe()
        monkeypatch.setattr("apps.billing.services._stripe", lambda: self.fake)

    def test_runs_only_the_pending_ones_that_are_due(self):
        assert process_stripe_cancellations() == 1

        assert {customer for _name, customer in self.fake.calls} == {"cus_due"}
        self.later.refresh_from_db()
        assert self.later.completed_at is None

    @override_settings(BILLING_ENABLED=False)
    def test_waits_while_billing_is_off(self):
        assert process_stripe_cancellations() == 0

        assert self.fake.calls == []
        self.due.refresh_from_db()
        assert self.due.completed_at is None


@override_settings(**BILLING_SETTINGS)
class TestASubscriptionThatTurnsUpAfterTheDelete(BaseTest):
    """A Checkout finished in another tab, or a late webhook, for a deleted organization's customer."""

    @classmethod
    def setUpTestData(cls):
        cls.cancellation = make_stripe_cancellation("cus_gone", completed_at=timezone.now())

    @pytest.fixture(autouse=True)
    def _pytest_fixtures(self, monkeypatch):
        self.queued = []
        monkeypatch.setattr("apps.billing.tasks.cancel_customer_subscriptions.delay", self.queued.append)

    def _sync(self, status):
        return sync_subscription_from_stripe(
            {"id": "sub_late", "customer": "cus_gone", "status": status, "items": {"data": []}, "metadata": {}}
        )

    def test_reopens_the_cancellation_and_queues_it(self):
        with self.captureOnCommitCallbacks(execute=True):
            assert self._sync("active") is None

        self.cancellation.refresh_from_db()
        assert self.cancellation.completed_at is None
        assert self.queued == [self.cancellation.pk]

    def test_an_ended_subscription_leaves_it_done(self):
        with self.captureOnCommitCallbacks(execute=True):
            assert self._sync("canceled") is None

        self.cancellation.refresh_from_db()
        assert self.cancellation.completed_at is not None
        assert self.queued == []

    def test_another_unknown_customer_reopens_nothing(self):
        with self.captureOnCommitCallbacks(execute=True):
            result = sync_subscription_from_stripe(
                {"id": "sub_x", "customer": "cus_stranger", "status": "active", "items": {"data": []}, "metadata": {}}
            )

        assert result is None
        self.cancellation.refresh_from_db()
        assert self.cancellation.completed_at is not None
        assert self.queued == []
