from ninja import Schema

from apps.billing.access import BillingSummaryOut
from apps.organizations.schemas import OrgSelectOut


class VersionOut(Schema):
    version: str


class OrgSummaryOut(Schema):
    id: int
    name: str
    slug: str


class AppUserOut(Schema):
    id: int
    email: str
    username: str
    first_name: str
    last_name: str
    timezone: str
    timezone_display: str
    avatar_url: str | None
    is_staff: bool
    is_superuser: bool
    is_hijacked: bool
    impersonation_banner_hidden: bool
    organizations: list[OrgSummaryOut]


class ImpersonateUserOut(Schema):
    id: int
    username: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    full_name: str
    avatar_url: str | None = None

    @staticmethod
    def resolve_full_name(obj) -> str:
        return obj.get_full_name()


class DevToolPortsOut(Schema):
    """The host ports of the local Mailpit and Silo consoles, which differ in each git worktree's stack."""

    mailpit: int
    silo_console: int


class AppContextOut(Schema):
    """Everything the SPA shell needs on load. Keys are camelCase because the SPA's app store reads them as-is."""

    user: AppUserOut | None
    org: OrgSelectOut | None
    organizations: list[OrgSummaryOut]
    orgMemberCount: int
    orgOwnerCount: int
    siteName: str
    instance: str
    debug: bool = False
    signupOpen: bool
    version: str
    billing: BillingSummaryOut
    # Only for a superuser, the one who gets the "Mailpit" and "Silo Admin" menu links.
    devToolPorts: DevToolPortsOut | None = None


class StaffUserOut(Schema):
    id: int
    full_name: str
    email: str


class MessageOut(Schema):
    message: str
