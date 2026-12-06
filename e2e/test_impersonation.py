"""
End-to-end tests for the impersonation banner shown above the nav while a superuser impersonates someone.

Hiding it lasts until the next impersonation starts, even for the same user.
"""

import pytest
from playwright.sync_api import Page, expect


@pytest.fixture()
def superuser(db):
    from apps.accounts.recipes import make_superuser

    return make_superuser("leslie.knope@pawnee.example", username="leslie", first_name="Leslie", last_name="Knope")


def _banner(page: Page):
    return page.get_by_role("status").filter(has_text="Impersonating")


def _impersonate(page: Page, live_server, name: str, *, open_search: bool = True):
    if open_search:
        page.goto(f"{live_server.url}/impersonate/")
    page.locator("#search").fill(name)
    page.locator("tbody tr").filter(has_text=name).click()
    page.wait_for_url(f"{live_server.url}/")


class TestImpersonationBanner:
    def test_banner_shows_who_is_impersonated(self, page: Page, live_server, sign_in, superuser, user):
        sign_in(superuser, "/")
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        expect(_banner(page)).to_have_count(0)

        _impersonate(page, live_server, "Michael Scott")

        expect(_banner(page)).to_contain_text("Michael Scott")
        expect(page.locator("#djhj")).to_have_count(0)

    def test_hide_lasts_until_the_next_impersonation(self, page: Page, live_server, sign_in, superuser, user):
        sign_in(superuser, "/impersonate/")
        _impersonate(page, live_server, "Michael Scott", open_search=False)

        # The banner hides at once, before the POST that saves it in the session finishes;
        # reloading before then can cancel the request, and the banner comes back.
        with page.expect_response("**/api/impersonation/hide-banner/"):
            _banner(page).get_by_role("button", name="Hide Banner").click()
        expect(_banner(page)).to_have_count(0)
        page.reload()
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        expect(_banner(page)).to_have_count(0)

        page.get_by_role("button", name="User Menu", exact=True).click()
        page.get_by_role("button", name="Stop Impersonating").click()
        page.wait_for_url(f"{live_server.url}/")
        _impersonate(page, live_server, "Michael Scott")

        expect(_banner(page)).to_contain_text("Michael Scott")

    def test_stop_impersonating_from_the_banner(self, page: Page, live_server, sign_in, superuser, user):
        sign_in(superuser, "/impersonate/")
        _impersonate(page, live_server, "Michael Scott", open_search=False)

        _banner(page).get_by_role("button", name="Stop Impersonating").click()
        page.wait_for_url(f"{live_server.url}/")

        expect(page.get_by_role("heading", name="Hi Leslie", exact=False)).to_be_visible()
        expect(_banner(page)).to_have_count(0)


class TestImpersonateSearchPagination:
    def test_pages_through_matching_users_and_impersonates_from_page_two(
        self, page: Page, live_server, sign_in, superuser
    ):
        from apps.accounts.recipes import make_user

        for i in range(22):
            make_user(
                f"branch{i:02d}@scranton.example",
                username=f"branch{i:02d}",
                first_name="Scranton",
                last_name=f"Staff{i:02d}",
            )

        sign_in(superuser, "/impersonate/")
        page.locator("#search").fill("scranton")

        expect(page.locator("tbody tr")).to_have_count(20)
        expect(page.get_by_text("1–20 of 22")).to_be_visible()
        expect(page.get_by_text("Page 1 of 2")).to_be_visible()

        page.get_by_role("button", name="Next Page").click()

        expect(page.locator("tbody tr")).to_have_count(2)
        expect(page.get_by_text("21–22 of 22")).to_be_visible()
        expect(page.get_by_text("Page 2 of 2")).to_be_visible()

        page.locator("tbody tr").filter(has_text="Scranton Staff21").click()
        page.wait_for_url(f"{live_server.url}/")
        expect(_banner(page)).to_contain_text("Scranton Staff21")


class TestImpersonateSearchFocus:
    def test_the_search_box_has_focus_on_every_visit(self, page: Page, live_server, sign_in, superuser):
        sign_in(superuser, "/")
        search = page.get_by_role("searchbox", name="Search")

        # `autofocus` would work only on the first page a load shows, so open it twice without reloading.
        for visit in (1, 2):
            expect(page.locator("html")).to_have_attribute("data-page", "/")
            page.get_by_role("button", name="User Menu", exact=True).click()
            page.get_by_role("link", name="Impersonate User").click()
            expect(page.locator("html")).to_have_attribute("data-page", "/impersonate/")
            expect(search, f"visit {visit}").to_be_focused()
            page.keyboard.type("Michael")
            expect(search).to_have_value("Michael")
            page.go_back()
