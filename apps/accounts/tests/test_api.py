import json

from apps.accounts.recipes import make_superuser, make_user
from testing import BaseTest


def _detail_url(pk: int) -> str:
    return f"/api/users/{pk}/"


class TestUserTimezoneAPI(BaseTest):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("testuser@example.com", timezone="America/Chicago")

    def setUp(self):
        self.sign_in(self.user)

    def test_patch_timezone_valid(self):
        resp = self.client.patch(
            _detail_url(self.user.pk),
            data=json.dumps({"timezone": "America/New_York"}),
            content_type="application/json",
        )
        assert resp.status_code == 200
        self.user.refresh_from_db()
        assert self.user.timezone == "America/New_York"

    def test_patch_timezone_invalid(self):
        resp = self.client.patch(
            _detail_url(self.user.pk),
            data=json.dumps({"timezone": "Invalid/Timezone"}),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_patch_other_user_forbidden(self):
        other_user = make_user("otheruser@example.com")
        resp = self.client.patch(
            _detail_url(other_user.pk),
            data=json.dumps({"timezone": "America/New_York"}),
            content_type="application/json",
        )
        assert resp.status_code in (403, 404)

    def test_get_user_includes_timezone(self):
        resp = self.client.get(_detail_url(self.user.pk))
        assert resp.status_code == 200
        assert resp.json()["timezone"] == "America/Chicago"


class TestImpersonateSearchAPI(BaseTest):
    URL = "/api/users/impersonate-search/"

    @classmethod
    def setUpTestData(cls):
        cls.superuser = make_superuser(
            "leslie@pawnee.example", username="leslie", first_name="Leslie", last_name="Knope"
        )
        cls.regular_user = make_user("ron@pawnee.example", username="ron", first_name="Ron", last_name="Swanson")

    def test_requires_superuser(self):
        self.sign_in(self.regular_user)
        resp = self.client.get(self.URL, {"q": "leslie"})
        assert resp.status_code == 403

    def test_paginates_results(self):
        created = [
            make_user(
                f"staffer{i:02d}@dundermifflin.example",
                username=f"staffer{i:02d}",
                first_name="Dunder",
                last_name=f"Member{i:02d}",
            )
            for i in range(25)
        ]
        # Inactive users and the requesting superuser should not appear.
        make_user(
            "inactive@dundermifflin.example",
            username="inactive_dunder",
            first_name="Dunder",
            last_name="Inactive",
            is_active=False,
        )

        self.sign_in(self.superuser)

        page1 = self.client.get(self.URL, {"q": "dunder"})
        assert page1.status_code == 200
        data1 = page1.json()
        assert data1["count"] == 25
        assert data1["num_pages"] == 2
        assert data1["current_page_num"] == 1
        assert data1["page_size"] == 20
        assert data1["previous"] is None
        assert data1["next"] is not None
        assert len(data1["results"]) == 20
        assert data1["results"][0]["full_name"] == "Dunder Member00"
        assert data1["results"][0]["email"] == "staffer00@dundermifflin.example"

        page2 = self.client.get(self.URL, {"q": "dunder", "page": 2})
        assert page2.status_code == 200
        data2 = page2.json()
        assert data2["count"] == 25
        assert data2["num_pages"] == 2
        assert data2["current_page_num"] == 2
        assert data2["previous"] is not None
        assert data2["next"] is None
        assert len(data2["results"]) == 5

        returned_ids = [row["id"] for row in data1["results"]] + [row["id"] for row in data2["results"]]
        assert returned_ids == [u.pk for u in created]

    def test_respects_page_size(self):
        for i in range(5):
            make_user(
                f"custom{i}@pawnee.example",
                username=f"custom{i}",
                first_name="Pawnee",
                last_name=f"Worker{i}",
            )
        self.sign_in(self.superuser)

        resp = self.client.get(self.URL, {"q": "pawnee", "page_size": 2, "page": 2})
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 6  # 5 Pawnee workers + regular_user (ron@pawnee.example); superuser excluded
        assert data["num_pages"] == 3
        assert data["current_page_num"] == 2
        assert data["page_size"] == 2
        assert len(data["results"]) == 2
