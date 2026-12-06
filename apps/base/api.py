from django.conf import settings
from django.db.models import Exists, OuterRef, Q
from django.utils import dateformat
from django.utils.timezone import now

from ninja import Query, Router, Schema, Status
from ninja.errors import HttpError
from ninja.pagination import paginate

from apps.accounts.models import User
from apps.base.schemas import AppContextOut, ImpersonateUserOut, MessageOut, StaffUserOut, VersionOut
from apps.base.templatetags.vite import _get_manifest, vite_settings
from apps.billing.access import org_billing_summary
from apps.notifications.services import notify
from apps.organizations.models import Organization, OrganizationMember
from apps.organizations.roles import get_org_role, role_permissions
from apps.organizations.session import get_member_count, get_owner_count, remove_org
from common.email import send_email
from common.ninja_pagination import make_pagination
from common.permissions import require_superuser
from common.timezones import get_timezone_label

router = Router(tags=["app"])

# Starting or stopping an impersonation logs in a different user, and Django's login() flushes the
# session when the user changes, so this flag clears itself on every new impersonation.
IMPERSONATION_BANNER_HIDDEN_KEY = "impersonation_banner_hidden"


def _get_app_version() -> str:
    if vite_settings.VITE_DEV_MODE is True:
        return "dev"
    try:
        manifest = _get_manifest()
    except (FileNotFoundError, ValueError):
        return "unknown"
    entry = manifest.get("js/app.ts") or {}
    return entry.get("file", "unknown")


@router.get("/version/", auth=None, response=VersionOut)
def get_version(request):
    return {"version": _get_app_version()}


@router.get("/app-context/", auth=None, response=AppContextOut)
def app_context(request):
    if not request.user.is_authenticated:
        return {
            "user": None,
            "org": None,
            "organizations": [],
            "orgMemberCount": 0,
            "orgOwnerCount": 0,
            "siteName": getattr(settings, "SITE_NAME", ""),
            "instance": getattr(settings, "INSTANCE", ""),
            "signupOpen": getattr(settings, "ACCOUNT_SIGNUP_OPEN", False),
            "version": _get_app_version(),
            "billing": org_billing_summary(None),
        }

    user = request.user
    org_ctx = getattr(request, "org", None)
    user_orgs = [
        {"id": o.pk, "name": o.name, "slug": o.slug} for o in Organization.objects.filter(organizationmember__user=user)
    ]
    org_data = None
    org_instance = None
    if org_ctx and org_ctx.pk:
        org_instance = org_ctx.instance
        if org_instance is None:
            # The organization was deleted (by another member) since this session selected it.
            remove_org(request)
    if org_instance is not None:
        # From the database, not the session, so a role change shows up on the next page load.
        role = get_org_role(user, org_instance)
        org_data = {
            "id": org_instance.pk,
            "name": org_instance.name,
            "slug": org_instance.slug,
            "role": role,
            "permissions": role_permissions(role),
        }

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "timezone": user.timezone,
            "timezone_display": get_timezone_label(user.timezone),
            "avatar_url": user.avatar_url,
            "is_staff": user.is_staff,
            "is_superuser": user.is_superuser,
            "is_hijacked": getattr(user, "is_hijacked", False),
            "impersonation_banner_hidden": request.session.get(IMPERSONATION_BANNER_HIDDEN_KEY, False),
            "organizations": user_orgs,
        },
        "org": org_data,
        "organizations": user_orgs,
        "orgMemberCount": get_member_count(request),
        "orgOwnerCount": get_owner_count(request),
        "siteName": getattr(settings, "SITE_NAME", ""),
        "instance": getattr(settings, "INSTANCE", ""),
        "debug": settings.DEBUG,
        "signupOpen": getattr(settings, "ACCOUNT_SIGNUP_OPEN", False),
        "version": _get_app_version(),
        "billing": org_billing_summary(org_instance),
        "devToolPorts": (
            {"mailpit": settings.MAILPIT_PORT, "silo_console": settings.SILO_CONSOLE_PORT}
            if user.is_superuser
            else None
        ),
    }


@router.post("/impersonation/hide-banner/", response={204: None})
def hide_impersonation_banner(request):
    if not getattr(request.user, "is_hijacked", False):
        raise HttpError(403, "You aren't impersonating anyone.")
    request.session[IMPERSONATION_BANNER_HIDDEN_KEY] = True
    return Status(204, None)


# Active users other than the superuser asking, where every word of `q` is in their first name, last name, username
# or email, or in the name or slug of an organization they belong to. Under /users/ like the users API, but here
# because it searches organizations, which apps.accounts can't import.
@router.get("/users/impersonate-search/", response=list[ImpersonateUserOut])
@paginate(make_pagination(default_page_size=20))
def impersonate_search(request, q: str = Query("")):
    require_superuser(request)
    qs = (
        User.objects.filter(is_active=True)
        .exclude(pk=request.user.pk)
        .only("id", "username", "email", "first_name", "last_name", "avatar_thumbnail")
    )
    for word in q.split():
        # Exists rather than a join, so a user in several matching organizations is listed once.
        in_matching_org = OrganizationMember.objects.filter(user=OuterRef("pk")).filter(
            Q(organization__name__icontains=word) | Q(organization__slug__icontains=word)
        )
        qs = qs.filter(
            Q(first_name__icontains=word)
            | Q(last_name__icontains=word)
            | Q(username__icontains=word)
            | Q(email__icontains=word)
            | Exists(in_matching_org)
        )
    return qs.order_by("first_name", "last_name", "id")


@router.get("/test-notifications/staff-users/", response=list[StaffUserOut])
def test_notifications_staff_users(request):
    require_superuser(request)
    users = User.objects.filter(is_staff=True).order_by("first_name", "last_name", "email")
    return [{"id": u.pk, "full_name": u.get_full_name() or u.username, "email": u.email} for u in users]


class TestNotificationIn(Schema):
    user_id: int
    send_email: bool = True
    send_in_app: bool = True


@router.post("/test-notifications/", response=MessageOut)
def send_test_notification(request, payload: TestNotificationIn):
    require_superuser(request)
    if not payload.send_email and not payload.send_in_app:
        raise HttpError(400, "Select at least one notification channel.")
    try:
        recipient = User.objects.get(pk=payload.user_id, is_staff=True)
    except User.DoesNotExist as exc:
        raise HttpError(400, "Invalid recipient.") from exc

    date_time = dateformat.format(now(), settings.SHORT_DATETIME_FORMAT)
    subject = f"Test Email ({date_time})"
    default_mailer = getattr(settings, "MAILERS", {}).get("default", {})
    mailer_options = default_mailer.get("OPTIONS") or {}
    debug_settings = [
        ("SETTINGS_MODULE", settings.SETTINGS_MODULE),
        ("MAILERS.default.BACKEND", default_mailer.get("BACKEND")),
        ("MAILERS.default.OPTIONS.host", mailer_options.get("host")),
        ("MAILERS.default.OPTIONS.port", mailer_options.get("port")),
        ("MAILERS.default.OPTIONS.username", mailer_options.get("username")),
        ("DEFAULT_FROM_EMAIL", settings.DEFAULT_FROM_EMAIL),
    ]
    context = {"subject": subject, "date_time": date_time, "debug_settings": debug_settings}

    if payload.send_email:
        send_email(
            recipient,
            recipients=[recipient],
            subject=subject,
            base_template_name="emails/test_email",
            context=context,
        )

    if payload.send_in_app:
        sender_org = request.org.instance if getattr(request.org, "id", None) else None
        if (
            sender_org is not None
            and not OrganizationMember.objects.filter(user=recipient, organization=sender_org).exists()
        ):
            raise HttpError(
                400,
                f"{recipient.get_full_name() or recipient.username} isn't a member of "
                f"{sender_org.name}. Switch to an organization they belong to (or none) "
                f"to send a personal-scope test notification.",
            )
        notify(
            [recipient],
            title="Test Notification",
            body="This is a test notification.",
            actor=request.user,
            organization=sender_org,
        )

    recipient_label = f"{recipient.get_full_name() or recipient.username} ({recipient.email})"
    # The email is queued for a Celery worker (common.email.queue_email), so it hasn't been sent yet.
    if payload.send_email and payload.send_in_app:
        return {"message": f"Email queued and in-app notification sent to {recipient_label}"}
    if payload.send_email:
        return {"message": f"Email queued for {recipient_label}"}
    return {"message": f"In-app notification sent to {recipient_label}"}
