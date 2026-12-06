"""
The superuser's search for someone to impersonate, at `/api/users/impersonate-search/`.

It lives in `apps.base` because it searches the organizations a user belongs to, which `apps.accounts` can't import.
"""

from apps.accounts.recipes import make_superuser, make_user
from apps.organizations.recipes import make_member, make_org
from testing import BaseTest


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


class TestImpersonateSearchMatching(BaseTest):
    URL = "/api/users/impersonate-search/"

    @classmethod
    def setUpTestData(cls):
        cls.superuser = make_superuser("leslie@example.com", first_name="Leslie", last_name="Knope")
        # Neither login's name, username nor email says "dunder", "paper" or "mifflin".
        cls.michael = make_user("owner@example.com", username="owner", first_name="Michael", last_name="Scott")
        cls.dwight = make_user("member@example.com", username="member", first_name="Dwight", last_name="Schrute")
        cls.dunder_mifflin = make_org(cls.michael, name="Dunder Mifflin Paper Company", slug="dunder-mifflin")
        make_member(cls.dunder_mifflin, cls.dwight)
        # Michael is also in a second organization that matches, to show he's listed once.
        make_member(make_org(name="Dunder Mifflin Infinity", slug="infinity"), cls.michael)
        # Negative controls: in another organization, in none, inactive, and the superuser asking.
        cls.ron = make_user("ron@example.com", username="ron", first_name="Ron", last_name="Swanson")
        make_org(cls.ron, name="Pawnee Parks", slug="pawnee-parks")
        cls.ryan = make_user("ryan@example.com", username="ryan", first_name="Ryan", last_name="Howard")
        make_member(
            cls.dunder_mifflin,
            make_user("creed@example.com", username="creed", first_name="Creed", last_name="Bratton", is_active=False),
        )
        make_member(cls.dunder_mifflin, cls.superuser)

    def setUp(self):
        self.sign_in(self.superuser)

    def _search(self, q):
        resp = self.client.get(self.URL, {"q": q})
        assert resp.status_code == 200
        data = resp.json()
        ids = [row["id"] for row in data["results"]]
        assert data["count"] == len(ids)
        return ids

    def test_matches_the_organizations_a_user_belongs_to(self):
        both = [self.dwight.pk, self.michael.pk]
        for q, expected in [
            ("dunder", both),
            ("Paper Company", both),
            ("dunder-mifflin", both),
            ("pawnee", [self.ron.pk]),
            ("infinity", [self.michael.pk]),
        ]:
            with self.subTest(q=q):
                assert self._search(q) == expected

    def test_every_word_has_to_match(self):
        for q, expected in [
            ("Michael Scott", [self.michael.pk]),
            ("  michael   scott ", [self.michael.pk]),
            ("mich sco", [self.michael.pk]),
            ("dunder michael", [self.michael.pk]),
            ("dunder ron", []),
            ("Michael Swanson", []),
            ("ryan howard", [self.ryan.pk]),
        ]:
            with self.subTest(q=q):
                assert self._search(q) == expected
