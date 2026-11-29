import json

from apps.accounts.recipes import make_user
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.organizations.models import Organization
from apps.organizations.recipes import make_org
from apps.teams.models import Team
from apps.teams.recipes import make_team
from testing import BaseTest


class TestDeletingAnOrganizationRemovesWhatBelongsToIt(BaseTest):
    """Teams and notifications live in apps above `organizations`, so what they lose is checked here."""

    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("michael@example.com")
        cls.org = make_org(cls.owner, name="Dunder Mifflin", slug="dunder-mifflin")
        make_team(cls.org, "Sales", members=[cls.owner])
        notify([cls.owner], title="Quarterly numbers", organization=cls.org)
        cls.other = make_org(cls.owner, name="Sabre", slug="sabre")
        make_team(cls.other, "Retail")
        cls.kept = [
            *notify([cls.owner], title="Printer sales", organization=cls.other),
            *notify([cls.owner], title="Welcome"),  # personal: no organization
        ]

    def test_its_teams_and_notifications_go_with_it_and_other_organizations_keep_theirs(self):
        self.sign_in(self.owner, self.org)

        response = self.client.post(
            "/api/organization-settings/delete/",
            data=json.dumps({"confirmation": "delete dunder-mifflin and all its data"}),
            content_type="application/json",
        )

        assert response.status_code == 200
        assert not Organization.objects.filter(pk=self.org.pk).exists()
        assert not Team.objects.filter(organization_id=self.org.pk).exists()
        assert not Notification.objects.filter(organization_id=self.org.pk).exists()
        assert list(Team.objects.values_list("name", flat=True)) == ["Retail"]
        assert set(Notification.objects.values_list("pk", flat=True)) == {n.pk for n in self.kept}
