"""End-to-end tests for the Account Settings pages' layout, which only a real browser measures."""

from playwright.sync_api import Page, expect

# Pages that share the tabs in AccountLayout.vue, whose five labels are wider than a phone.
PAGES = {
    "Email Addresses": "/accounts/email/",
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


class TestRemoveEmailAddress:
    def test_remove_asks_in_a_modal(self, page: Page, sign_in, user, api_idle):
        from allauth.account.models import EmailAddress

        from apps.accounts.recipes import make_email_address

        make_email_address(user, "prison.mike@dundermifflin.com")
        sign_in(user, "/accounts/email/")
        primary_row = page.get_by_role("listitem").filter(has_text=user.email)
        expect(primary_row.get_by_role("button", name="Make Primary")).to_be_hidden()
        expect(primary_row.get_by_role("button", name="Remove")).to_be_hidden()

        secondary_row = page.get_by_role("listitem").filter(has_text="prison.mike@dundermifflin.com")

        # It used to ask with the browser's confirm(), which Playwright dismisses, so nothing was removed.
        secondary_row.get_by_role("button", name="Remove", exact=True).click()
        dialog = page.get_by_role("dialog", name="Remove Email Address")
        expect(dialog).to_contain_text("Remove prison.mike@dundermifflin.com from your account?")

        dialog.get_by_role("button", name="Cancel").click()
        expect(dialog).to_be_hidden()
        api_idle()
        assert EmailAddress.objects.filter(email="prison.mike@dundermifflin.com").exists()

        secondary_row.get_by_role("button", name="Remove", exact=True).click()
        dialog.get_by_role("button", name="OK").click()

        expect(page.get_by_text("Email removed.", exact=True)).to_be_visible()
        expect(page.get_by_text("prison.mike@dundermifflin.com")).to_be_hidden()
        assert list(EmailAddress.objects.filter(user=user).values_list("email", flat=True)) == [user.email]
