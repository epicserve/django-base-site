"""
After a deploy, a page that was already open offers to reload, in a toast that stays until it's used or closed.

The page asks `/api/version/` for the build every 5 minutes. The test answers with a different build, as a deploy
would, and jumps the page's clock ahead rather than wait for the poll.
"""

import json

from playwright.sync_api import Page, Route, expect

HEADING = "Hi Michael, let's build something."
UPDATE_TEXT = "A new version is available."


def _answer_with_a_new_build(route: Route):
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"version": "app-NEWBUILD.js"}))


class TestNewVersion:
    def test_an_open_page_offers_a_reload_after_a_deploy(self, page: Page, sign_in, user, org):
        page.clock.install()
        sign_in(user, "/")
        expect(page.get_by_role("heading", name=HEADING)).to_be_visible()

        page.route("**/api/version/", _answer_with_a_new_build)
        with page.expect_response("**/api/version/"):
            page.clock.fast_forward("05:00")

        toasts = page.get_by_role("region", name="Notifications (F8)").get_by_role("listitem")
        toast = toasts.filter(has_text=UPDATE_TEXT)
        expect(toast).to_be_visible()
        # An ordinary toast closes after 4 seconds; this one waits for the user.
        page.clock.fast_forward("00:10")
        expect(toast).to_be_visible()

        page.unroute("**/api/version/")
        with page.expect_event("load"):
            toast.get_by_role("button", name="Reload").click()

        expect(page.get_by_role("heading", name=HEADING)).to_be_visible()
        expect(toasts.filter(has_text=UPDATE_TEXT)).to_have_count(0)
