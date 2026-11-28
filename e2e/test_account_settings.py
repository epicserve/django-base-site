"""End-to-end tests for the Account Settings pages' layout, which only a real browser measures."""

from playwright.sync_api import Page, expect

# Pages that share the tabs in AccountLayout.vue, whose five labels are wider than a phone.
PAGES = {
    "Notifications": "/accounts/notifications/",
    "General": "/accounts/general/",
}


class TestAccountSettingsOnAPhone:
    def test_the_page_does_not_scroll_sideways(self, page: Page, phone, sign_in, user, subtests):
        for tab, path in PAGES.items():
            with subtests.test(tab):
                sign_in(user, path)
                expect(page.get_by_role("link", name="Notifications", exact=True)).to_be_visible()

                # The tabs used to sit in one row that ran past the window and widened the whole page.
                width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                assert width[0] <= width[1]
