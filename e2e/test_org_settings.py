"""
End-to-end tests for the organization settings pages (/organizations/<slug>/settings/...).

Each tab's API needs a permission that only the owner role grants (apps/organizations/roles.py). The Members and
Teams tabs load lists that the API paginates (`DEFAULT_PAGE_SIZE` rows per page), so they must follow every page;
`getAllResults()` itself is covered in frontend/js/utils/api.test.ts.
"""

import re

import pytest
from playwright.sync_api import Page, expect

MEMBERS_PATH = "/organizations/dunder-mifflin/settings/members/"
TEAMS_PATH = "/organizations/dunder-mifflin/settings/teams/"


@pytest.fixture()
def more_than_a_page():
    from django.conf import settings

    return settings.DEFAULT_PAGE_SIZE + 5


@pytest.fixture()
def dwight(org):
    from apps.accounts.recipes import make_user
    from apps.organizations.recipes import make_member

    return make_member(org, make_user("dwight.schrute@dundermifflin.com", first_name="Dwight", last_name="Schrute"))


class TestMembersTab:
    def test_lists_every_page(self, page: Page, live_server, sign_in, org, user, more_than_a_page, subtests):
        from apps.accounts.models import User
        from apps.organizations.models import OrganizationInvite, OrganizationMember
        from apps.teams.models import Team

        employees = User.objects.bulk_create(
            User(username=f"employee{i:03d}", email=f"employee{i:03d}@dundermifflin.com", first_name="Employee")
            for i in range(more_than_a_page)
        )
        OrganizationMember.objects.bulk_create(OrganizationMember(organization=org, user=u) for u in employees)
        OrganizationInvite.objects.bulk_create(
            OrganizationInvite(
                organization=org, sender=user, invitee_email=f"guest{i:03d}@dundermifflin.com", key=f"{i:032d}"
            )
            for i in range(more_than_a_page)
        )
        Team.objects.bulk_create(Team(organization=org, name=f"Team {i:03d}") for i in range(more_than_a_page))
        sign_in(user, MEMBERS_PATH)

        with subtests.test("members"):
            expect(page.get_by_text(re.compile(r"^employee\d+@dundermifflin\.com$"))).to_have_count(more_than_a_page)

        with subtests.test("invites"):
            expect(page.get_by_text(re.compile(r"^guest\d+@dundermifflin\.com$"))).to_have_count(more_than_a_page)

        with subtests.test("teams"):
            page.goto(f"{live_server.url}{TEAMS_PATH}")
            expect(page.get_by_text(re.compile(r"^Team \d{3}$"))).to_have_count(more_than_a_page)

    def test_invites(self, page: Page, sign_in, org, user, subtests):
        from apps.accounts.recipes import make_user
        from apps.organizations.recipes import make_invite

        make_invite(org, user, email="jim.halpert@dundermifflin.com")
        make_invite(org, user, email="pam.beesly@dundermifflin.com", expired=True)
        dwight = make_user("dwight.schrute@dundermifflin.com", first_name="Dwight", last_name="Schrute")
        make_invite(org, user, invitee=dwight)
        sign_in(user, MEMBERS_PATH)

        with subtests.test("badges pending and expired invites"):
            pending_row = page.get_by_role("row").filter(has_text="jim.halpert@dundermifflin.com")
            expired_row = page.get_by_role("row").filter(has_text="pam.beesly@dundermifflin.com")
            expect(pending_row.get_by_text("Pending", exact=True)).to_be_visible()
            expect(expired_row.get_by_text("Expired", exact=True)).to_be_visible()
            expect(expired_row.get_by_text("Pending", exact=True)).to_have_count(0)

        with subtests.test("names an invitee who has an account"):
            invite_row = page.get_by_role("row").filter(has_text="dwight.schrute@dundermifflin.com")
            expect(invite_row.get_by_text("Dwight Schrute", exact=True)).to_be_visible()


class TestMembersTabOnAPhone:
    def test_the_page_does_not_scroll_sideways(self, page: Page, phone, sign_in, org, user, subtests):
        from apps.accounts.recipes import make_user
        from apps.organizations.recipes import make_invite, make_member

        for i in range(12):
            email = f"employee{i:02d}.with.a.long.address@dundermifflin.com"
            make_member(org, make_user(email, first_name="Employee", last_name=f"{i:02d}"))
        make_invite(org, user, email="guest.with.a.long.address@dundermifflin.com")
        sign_in(user, MEMBERS_PATH)
        expect(page.get_by_text("guest.with.a.long.address@dundermifflin.com")).to_be_visible()

        with subtests.test("the page fits the window"):
            # The tables are wider than the window, and used to widen the whole page instead of scrolling inside it.
            width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            assert width[0] <= width[1]

        with subtests.test("a row's controls can be tapped"):
            row = page.get_by_role("row", name=re.compile("employee00.with.a.long.address@dundermifflin.com"))
            row.get_by_role("button", name="Remove").click()
            expect(page.get_by_role("dialog")).to_contain_text("Remove Employee 00 from Dunder Mifflin?")


class TestChangeRole:
    def test_an_owner_makes_a_member_an_owner(self, page: Page, sign_in, org, user, dwight):
        from apps.organizations.models import OrganizationMember
        from apps.organizations.roles import OrgRole

        sign_in(user, MEMBERS_PATH)
        row = page.get_by_role("row", name=re.compile("dwight.schrute@dundermifflin.com"))
        expect(row.get_by_text("Member", exact=True)).to_be_visible()

        row.get_by_role("button", name="Change Role").click()
        dialog = page.get_by_role("dialog")
        expect(dialog).to_contain_text("Change Dwight Schrute's role from member to owner?")
        dialog.get_by_role("button", name="OK").click()

        expect(row.get_by_text("Owner", exact=True)).to_be_visible()
        assert OrganizationMember.objects.get(organization=org, user=dwight).role == OrgRole.OWNER


class TestNonOwner:
    def test_org_menu_hides_settings_link(self, page: Page, sign_in, dwight):
        sign_in(dwight, "/")

        page.get_by_role("button", name="Dunder Mifflin").click()

        # The UI calls it an organization everywhere, as in "Create Organization".
        switch = page.get_by_role("link", name="Switch Organization", exact=True)
        expect(switch).to_be_visible()
        expect(page.get_by_role("link", name="Settings", exact=True)).to_have_count(0)
        switch.click()
        expect(page.get_by_role("heading", name="Switch Organization", exact=True)).to_be_visible()

    def test_settings_redirect_home(self, page: Page, live_server, sign_in, dwight):
        # The settings APIs are owner-only; a member who types the URL used to get "No members." and an invite form.
        # frontend/js/utils/routeGuard.test.ts covers every tab; this checks the router uses it.
        sign_in(dwight, MEMBERS_PATH)

        expect(page).to_have_url(f"{live_server.url}/")
        expect(page.get_by_text("Invite a Member")).to_have_count(0)


class TestDeleteOrganization:
    GENERAL_PATH = "/organizations/dunder-mifflin/settings/general/"

    def test_an_owner_deletes_the_organization(self, page: Page, live_server, sign_in, org, user, dwight, subtests):
        from django.core import mail

        from apps.organizations.models import Organization

        sign_in(user, self.GENERAL_PATH)
        page.get_by_role("button", name="Delete Organization").click()
        dialog = page.get_by_role("dialog")
        confirm = dialog.get_by_role("button", name="Delete This Organization")
        field = dialog.get_by_label("Type “delete dunder-mifflin and all its data” to Confirm")

        with subtests.test("warns there's no undo and keeps the button off"):
            expect(dialog).to_contain_text("This can't be undone")
            expect(dialog).to_contain_text("removed and emailed")
            expect(confirm).to_be_disabled()
            field.fill("dunder-mifflin")
            expect(confirm).to_be_disabled()

        with subtests.test("deletes it once the phrase matches"):
            field.fill("delete dunder-mifflin and all its data")
            expect(confirm).to_be_enabled()
            confirm.click()
            expect(page.get_by_text("Organization deleted.", exact=True)).to_be_visible()
            expect(page).to_have_url(f"{live_server.url}/")
            assert not Organization.objects.filter(pk=org.pk).exists()
            assert [m.to[0] for m in mail.outbox if "has been deleted" in m.subject] == [
                "Dwight Schrute <dwight.schrute@dundermifflin.com>"
            ]

    def test_a_member_is_not_offered_it(self, page: Page, sign_in, dwight):
        # A member can't open the General tab at all (the router sends them home), so there's no button to find.
        sign_in(dwight, self.GENERAL_PATH)

        expect(page.get_by_role("button", name="Delete Organization")).to_have_count(0)
