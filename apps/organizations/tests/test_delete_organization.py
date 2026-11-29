import json

from django.core import mail

import pytest

from apps.accounts.recipes import make_user
from apps.organizations.models import Organization, OrganizationInvite, OrganizationMember
from apps.organizations.recipes import make_invite, make_member, make_org
from apps.organizations.roles import OrgPerm, OrgRole
from testing import BaseTest

URL = "/api/organization-settings/delete/"
PHRASE = "delete dunder-mifflin and all its data"


class TestDeleteOrganization(BaseTest):
    """Dunder Mifflin, owned by Michael, with Dwight and Pam as members, and Michael also in Sabre."""

    @classmethod
    def setUpTestData(cls):
        cls.org = make_org(name="Dunder Mifflin", slug="dunder-mifflin")
        cls.michael = make_user("michael@example.com", first_name="Michael", last_name="Scott")
        make_member(cls.org, cls.michael, role=OrgRole.OWNER, is_primary=True)
        cls.dwight = make_user("dwight@example.com", first_name="Dwight", last_name="Schrute")
        make_member(cls.org, cls.dwight)
        cls.pam = make_user("pam@example.com", first_name="Pam", last_name="Beesly")
        make_member(cls.org, cls.pam)
        make_invite(cls.org, cls.michael, email="jim@example.com")
        cls.sabre = make_org(name="Sabre", slug="sabre")
        make_member(cls.sabre, cls.michael, role=OrgRole.OWNER)

    @pytest.fixture(autouse=True)
    def _pytest_fixtures(self, monkeypatch):
        self.monkeypatch = monkeypatch

    def _delete(self, confirmation=PHRASE):
        return self.client.post(URL, data=json.dumps({"confirmation": confirmation}), content_type="application/json")

    def test_an_owner_deletes_the_organization_and_what_belongs_to_it(self):
        self.sign_in(self.michael, self.org)

        with self.captureOnCommitCallbacks(execute=True):
            response = self._delete()

        assert response.status_code == 200
        assert response.json() == {"success": True}
        assert not Organization.objects.filter(pk=self.org.pk).exists()
        assert not OrganizationMember.objects.filter(organization_id=self.org.pk).exists()
        assert not OrganizationInvite.objects.filter(organization_id=self.org.pk).exists()
        # Nothing else is touched: the other organization, and the people.
        assert OrganizationMember.objects.filter(organization=self.sabre, user=self.michael).exists()
        assert {self.michael.pk, self.dwight.pk, self.pam.pk} <= set(
            type(self.michael).objects.values_list("pk", flat=True)
        )

    def test_every_other_member_gets_an_email_of_their_own(self):
        self.sign_in(self.michael, self.org)

        with self.captureOnCommitCallbacks(execute=True):
            self._delete()

        assert sorted(message.to[0].split("<")[-1].rstrip(">") for message in mail.outbox) == [
            "dwight@example.com",
            "pam@example.com",
        ]
        assert all(len(message.to) == 1 for message in mail.outbox)
        message = mail.outbox[0]
        assert message.subject == "The Dunder Mifflin organization has been deleted"
        assert "permanently deleted" in message.body
        assert "Michael Scott" in message.body

    def test_the_session_moves_to_the_deleters_other_organization(self):
        self.sign_in(self.michael, self.org)

        self._delete()

        context = self.client.get("/api/app-context/").json()
        assert context["org"]["slug"] == "sabre"

    def test_the_session_has_no_organization_when_it_was_the_deleters_only_one(self):
        owner = make_user("owner@example.com")
        only = make_org(owner, name="Only Co", slug="only-co")
        self.sign_in(owner, only)

        response = self.client.post(
            URL, data=json.dumps({"confirmation": "delete only-co and all its data"}), content_type="application/json"
        )

        assert response.status_code == 200
        assert self.client.get("/api/app-context/").json()["org"] is None

    def test_a_wrong_confirmation_is_a_field_error_and_deletes_nothing(self):
        self.sign_in(self.michael, self.org)

        for confirmation in ["", "dunder-mifflin", "delete sabre and all its data", PHRASE.upper()]:
            with self.subTest(confirmation=confirmation):
                response = self._delete(confirmation)

                assert response.status_code == 422 or response.status_code == 400
                assert "confirmation" in response.json()
                assert Organization.objects.filter(pk=self.org.pk).exists()
        assert mail.outbox == []

    def test_an_owner_demoted_while_the_request_waited_cannot_delete_it(self):
        """
        The permission is checked again from the locked membership rows, after the organization's lock.

        Another owner's demotion can commit between the first check and the lock; this stands in for that by
        demoting Michael right after the first check passes.
        """
        from apps.organizations import api

        first_check = api.require_org_perm

        def check_then_demote(request, perm):
            org = first_check(request, perm)
            OrganizationMember.objects.filter(organization=org, user=self.michael).update(role=OrgRole.MEMBER)
            return org

        self.sign_in(self.michael, self.org)
        self.monkeypatch.setattr(api, "require_org_perm", check_then_demote)

        response = self._delete()

        assert response.status_code == 403
        assert Organization.objects.filter(pk=self.org.pk).exists()

    def test_a_member_cannot_delete_it(self):
        self.sign_in(self.dwight, self.org)

        response = self._delete()

        assert response.status_code == 403
        assert Organization.objects.filter(pk=self.org.pk).exists()

    def test_without_a_selected_organization_nothing_is_deleted(self):
        self.sign_in(self.michael, self.org)
        session = self.client.session
        del session["organization_data"]
        session.save()

        response = self._delete()

        assert response.status_code == 403
        assert Organization.objects.filter(pk=self.org.pk).exists()

    def test_an_anonymous_visitor_cannot_delete_it(self):
        response = self._delete()

        assert response.status_code in {401, 403}
        assert Organization.objects.filter(pk=self.org.pk).exists()

    def test_only_owners_hold_the_permission(self):
        from apps.organizations.roles import role_permissions

        assert OrgPerm.DELETE_ORGANIZATION in role_permissions(OrgRole.OWNER)
        assert OrgPerm.DELETE_ORGANIZATION not in role_permissions(OrgRole.MEMBER)


class TestAnotherMembersSessionAfterTheDelete(BaseTest):
    """Pam still has the deleted organization selected in her session."""

    @classmethod
    def setUpTestData(cls):
        cls.pam = make_user("pam@example.com")
        cls.org = make_org(cls.pam, name="Dunder Mifflin", slug="dunder-mifflin")

    def test_app_context_drops_the_organization_instead_of_showing_it(self):
        self.sign_in(self.pam, self.org)
        Organization.objects.filter(pk=self.org.pk).delete()

        response = self.client.get("/api/app-context/")

        assert response.status_code == 200
        assert response.json()["org"] is None
        assert response.json()["organizations"] == []
        # Dropped from the session too, not only from the response, with the counts it keeps brought up to date.
        session = self.client.session
        assert "organization_data" not in session
        assert session["org_member_count"] == "0"
        assert session["org_owner_count"] == "0"
