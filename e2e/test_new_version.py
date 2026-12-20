"""
After a deploy, a page that was already open offers to reload, in a toast that stays until it's used or closed.

Every `/api/` response names the build in its `X-App-Version` header. Once the page has loaded, the test adds a
different build to every API response, as a deploy would, and jumps the page's clock to its next notifications poll.
"""

from playwright.sync_api import Page, Route, expect

HEADING = "Hi Michael, let's build something."
UPDATE_TEXT = "A new version is available."


def _answer_from_a_new_build(route: Route):
    response = route.fetch()
    route.fulfill(response=response, headers={**response.headers, "x-app-version": "app-NEWBUILD.js"})


class TestNewVersion:
    def test_an_open_page_offers_a_reload_after_a_deploy(self, page: Page, sign_in, user, org, api_idle):
        page.clock.install()
        sign_in(user, "/")
        expect(page.get_by_role("heading", name=HEADING)).to_be_visible()
        api_idle()

        page.route("**/api/**", _answer_from_a_new_build)
        # The bell asks for unread notifications every 20 seconds. Any API call would do.
        with page.expect_response(lambda response: "/api/notifications/" in response.url):
            page.clock.fast_forward("00:20")

        toasts = page.get_by_role("region", name="Notifications (F8)").get_by_role("listitem")
        toast = toasts.filter(has_text=UPDATE_TEXT)
        expect(toast).to_be_visible()
        # An ordinary toast closes after 4 seconds; this one waits for the user.
        page.clock.fast_forward("00:10")
        expect(toast).to_be_visible()

        page.unroute("**/api/**")
        with page.expect_event("load"):
            toast.get_by_role("button", name="Reload").click()

        expect(page.get_by_role("heading", name=HEADING)).to_be_visible()
        expect(toasts.filter(has_text=UPDATE_TEXT)).to_have_count(0)
