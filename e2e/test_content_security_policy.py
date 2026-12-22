"""
The pages break no part of the Content-Security-Policy.

A browser blocks whatever the policy doesn't allow, and fires a `securitypolicyviolation` event. These tests fail on
any such event, so a change that needs a new source has to add it to `content_security_policy()` in
config/settings/_base.py. They load the built assets; the Vite dev server's allowances are checked by hand.
"""

import base64
import re

import pytest
from playwright.sync_api import Page, expect

RECORD_VIOLATIONS = """
document.addEventListener('securitypolicyviolation', (event) =>
  window.recordViolation(
    `${location.pathname}: ${event.violatedDirective} blocked ${event.blockedURI || 'inline'} ${event.sample}`.trim(),
  ),
);
"""

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture()
def violations(page: Page) -> list[str]:
    found: list[str] = []
    page.expose_function("recordViolation", lambda violation: found.append(violation))
    page.add_init_script(RECORD_VIOLATIONS)
    return found


# True once the page has asked for everything it shows: the SPA has mounted the page for this path (App.vue sets
# `data-page`), no `api` call is on its way (`frontend/js/utils/api.ts` keeps `data-api-pending`), every image has
# loaded or been blocked, and the fonts its text uses have loaded. Reading `offsetHeight` lays the page out first, which
# is when the browser asks for those fonts. The admin isn't the SPA, so only the last two apply there.
PAGE_SETTLED = """
() => {
  const root = document.documentElement;
  const spa = 'apiPending' in root.dataset;
  if (spa && (root.dataset.page !== location.pathname || root.dataset.apiPending !== '0')) return false;
  void document.body.offsetHeight;
  return [...document.images].every((image) => image.complete) && document.fonts.status === 'loaded';
}
"""


def _settle(page: Page):
    page.wait_for_function(PAGE_SETTLED)


def _visit(page: Page, url: str):
    page.goto(url)
    _settle(page)


class TestNoPageBreaksThePolicy:
    def test_signed_out_pages(self, page: Page, live_server, violations):
        for path in ["/accounts/login/", "/accounts/signup/", "/accounts/password/reset/"]:
            _visit(page, f"{live_server.url}{path}")

        assert violations == []

    def test_signed_in_pages(self, page: Page, live_server, sign_in, user, org, violations):
        sign_in(user, "/")
        _settle(page)

        for path in [
            "/notifications/",
            "/accounts/general/",
            "/accounts/email/",
            "/accounts/security/",
            # Shows the QR code, an image from /qr/.
            "/accounts/security/totp/",
            "/accounts/security/passkeys/",
            "/accounts/notifications/",
            "/organizations/dunder-mifflin/settings/general/",
            "/organizations/dunder-mifflin/settings/members/",
            "/organizations/dunder-mifflin/settings/teams/",
            "/organizations/create/",
            "/not-a-page/",
        ]:
            _visit(page, f"{live_server.url}{path}")
        # The avatar cropper shows a data: URL copy of the chosen image.
        _visit(page, f"{live_server.url}/accounts/general/")
        page.get_by_role("button", name="Change Photo").click()
        page.locator('input[type="file"]').set_input_files(
            {"name": "michael.png", "mimeType": "image/png", "buffer": PNG}
        )
        cropper = page.get_by_test_id("avatar-cropper")
        expect(cropper.locator("img").first).to_have_attribute("src", re.compile(r"^data:image/png;"))
        cropper.get_by_role("button", name="Zoom in").click()

        assert violations == []

    def test_the_admin(self, page: Page, live_server, admin_user, violations):
        _visit(page, f"{live_server.url}/admin/login/")
        # allauth signs people in by email, the admin included.
        page.get_by_label("Username").fill(admin_user.email)
        page.get_by_label("Password").fill("password")
        page.get_by_role("button", name="Log in").click()
        page.wait_for_url(f"{live_server.url}/admin/", timeout=10000)

        for path in ["/admin/", "/admin/accounts/user/", f"/admin/accounts/user/{admin_user.pk}/change/"]:
            _visit(page, f"{live_server.url}{path}")

        assert violations == []
