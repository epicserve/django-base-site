"""Error reporting to Sentry, which is on when SENTRY_DSN is set."""

from django.conf import settings

import sentry_sdk
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration


def init_sentry() -> None:
    """Report errors from Django and Celery to Sentry, if SENTRY_DSN is set. `BaseConfig.ready()` calls it."""
    if not settings.SENTRY_DSN:
        return
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.INSTANCE,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        # Request bodies hold what people type, such as the email addresses they invite, and so do local variables once
        # a view has read it: Sentry filters only names like password, token and key. Since sentry-sdk 3, Sentry also
        # sends, unless `data_collection` turns it off: who the user is (id, email, username, IP address), the
        # parameters of SQL queries (a session key, an email address), Celery task arguments (every email's recipients
        # and text go through one), and cookies and headers whose names don't look secret, X-Forwarded-For included.
        # apps/base/tests/test_sentry.py checks all of that.
        data_collection={
            "user_info": False,
            "stack_frame_variables": False,
            "http_bodies": [],
            "database_query_data": False,
            "queues": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "denylist", "terms": ["forwarded", "x-real-ip"]}},
        },
        # A second guard on request bodies, in case `http_bodies` changes meaning.
        max_request_body_size="never",
    )
