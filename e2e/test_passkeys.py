"""End-to-end tests for adding a passkey and signing in with it, using Chromium's virtual authenticator."""

import re

import pytest
from allauth.mfa.models import Authenticator
from playwright.sync_api import Page, expect


@pytest.fixture(autouse=True)
def _virtual_authenticator(page: Page):
    # Stands in for a platform authenticator (Touch ID, Windows Hello) for this tab.
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    cdp.send(
        "WebAuthn.addVirtualAuthenticator",
        {
            "options": {
                "protocol": "ctap2",
                "transport": "internal",
                "hasResidentKey": True,
                "hasUserVerification": True,
                "isUserVerified": True,
            }
        },
    )


def _add_passkey(page: Page, *, passwordless: bool):
    page.get_by_placeholder("MacBook, YubiKey, iPhone…").fill("Michael's Laptop")
    page.get_by_role("checkbox", name="Allow this passkey to sign me in without a password").set_checked(passwordless)
    page.get_by_role("button", name="Add Passkey").click()


class TestAddPasskey:
    @pytest.mark.parametrize(("passwordless", "kind"), [(True, "Passwordless"), (False, "Two-Factor")])
    def test_add(self, page: Page, sign_in, user, passwordless, kind):
        # allauth makes a passkey passwordless when the begin request has a `passwordless` parameter at all, so
        # unchecking the box has to leave it out rather than send `passwordless=false`.
        sign_in(user, "/accounts/security/passkeys/")

        _add_passkey(page, passwordless=passwordless)

        expect(page.get_by_text("Michael's Laptop")).to_be_visible()
        expect(page.get_by_text(kind, exact=True)).to_be_visible()
        authenticator = Authenticator.objects.get(user=user, type=Authenticator.Type.WEBAUTHN)
        # `None` for a two-factor passkey: allauth only asks the authenticator about it for a passwordless one.
        assert bool(authenticator.wrap().is_passwordless) is passwordless


class TestManagePasskeys:
    def test_rename_and_remove_in_modals(self, page: Page, sign_in, user):
        # Both used to ask with the browser's prompt() and confirm().
        sign_in(user, "/accounts/security/passkeys/")
        _add_passkey(page, passwordless=True)
        expect(page.get_by_text("Michael's Laptop")).to_be_visible()

        page.get_by_role("button", name="Rename").click()
        dialog = page.get_by_role("dialog", name="Rename Passkey")
        name = dialog.get_by_label("Name", exact=True)
        expect(name).to_have_value("Michael's Laptop")
        # It opens in the field with the old name selected, so typing replaces it.
        expect(name).to_be_focused()
        page.keyboard.type("Scranton Desktop")
        page.keyboard.press("Enter")

        expect(page.get_by_text("Passkey renamed.", exact=True)).to_be_visible()
        expect(dialog).to_be_hidden()
        expect(page.get_by_text("Scranton Desktop")).to_be_visible()
        assert Authenticator.objects.get(user=user, type=Authenticator.Type.WEBAUTHN).wrap().name == "Scranton Desktop"

        page.get_by_role("button", name="Remove").click()
        dialog = page.get_by_role("dialog", name="Remove Passkey")
        expect(dialog).to_contain_text('Remove the passkey "Scranton Desktop"?')
        dialog.get_by_role("button", name="OK").click()

        expect(page.get_by_text("Passkey removed.", exact=True)).to_be_visible()
        expect(page.get_by_text("Scranton Desktop")).to_be_hidden()
        assert not Authenticator.objects.filter(user=user, type=Authenticator.Type.WEBAUTHN).exists()


class TestSignInWithAPasskey:
    def test_loads_the_app_context_once(self, page: Page, live_server, sign_in, user):
        # Signing in ends with a full page load, which fetches /api/app-context/ for the new session. The login page
        # used to fetch it once more just before leaving, and the page load threw that away.
        sign_in(user, "/accounts/security/passkeys/")
        _add_passkey(page, passwordless=True)
        expect(page.get_by_text("Michael's Laptop")).to_be_visible()
        # The virtual authenticator answers the email field's passkey autofill request at once, so the login page
        # would sign in on its own while the click waits for the page transition to finish. Turn autofill off.
        page.add_init_script("PublicKeyCredential.isConditionalMediationAvailable = async () => false;")
        page.goto(f"{live_server.url}/accounts/logout/")
        page.wait_for_url(re.compile(r"/accounts/login"), timeout=10000)
        expect(page.get_by_role("button", name="Sign In with a Passkey")).to_be_visible()
        requests = []
        page.on("request", lambda request: "/api/app-context/" in request.url and requests.append(request.url))

        page.get_by_role("button", name="Sign In with a Passkey").click()

        page.wait_for_url(f"{live_server.url}/", timeout=10000)
        expect(page.get_by_role("button", name=re.compile(r"^Notifications"))).to_be_visible()
        assert len(requests) == 1
