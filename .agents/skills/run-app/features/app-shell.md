# App Shell

What surrounds every signed-in page: the home page, the header with its organization menu and user menu, the theme toggle, the timezone prompt, toasts, and the 404 page. Also the route guards that decide where a page sends someone who can't open it.

## Routes

| Route | Name | |
|---|---|---|
| `/` | `home` | `requiresAuth` |
| any unknown path | `not-found` | Signed out, it has no header |

The app shows "Loading..." until `/api/app-context/` answers.

## Login and Data

Any seeded login. `owner@example.com` has an organization; `user@example.com` has none, so the header shows "Create Organization". The staff-only menu items need the superuser ([staff.md](staff.md)).

## What's on Screen

- **Home:** the heading "Hi {first name}, let's build something.", and "Open Django Admin" for staff.
- **Header**, left to right: the site name (a link to `/`), the bell ([notifications.md](notifications.md)), the organization control ([organizations.md](organizations.md)), and the avatar button, "User Menu", that opens the user menu.
- **User menu:** "Account Settings", the theme buttons ("Light Theme", "Dark Theme", "Auto Theme", with `aria-pressed`) and "Sign Out" for everyone. Staff and superusers get more ([staff.md](staff.md)), and "Debug Toolbar" shows only with DEBUG on.
- **Small screens:** below Tailwind's `lg` breakpoint, a menu button ("Open Menu" / "Close Menu") replaces the header controls and repeats their items.
- **Toasts:** bottom right, in the region "Notifications (F8)", for 4 seconds (5 for a new notification). One `AppToast` in `App.vue` serves every page, signed in or out.
- **New version:** after a deploy, an open page shows the toast "A new version is available." with "Reload". It stays until it's used or closed. Every `/api/` response names the build in its `X-App-Version` header (`apps/base/middleware.py`), so any API call, such as the bell's 20-second poll, can reveal a deploy. Pages that make few API calls also ask `/api/version/` every 5 minutes and whenever the tab is shown again.
- **404:** the heading "404", "Page Not Found", and "Go Home".

## Route Guards

`frontend/js/utils/routeGuard.ts`. A page that "just goes home" is usually one of these:

| Route meta | Who | Goes to |
|---|---|---|
| `requiresAuth` | signed out | `/accounts/login/?next=<path>` |
| `guest` | signed in | `/` |
| `superuserOnly` | not a superuser | `/` |
| an org settings tab | lacks its permission | the first tab they can open, else `/` |
| `pricing` | billing off | `/` signed in, else the login page |

## Pitfalls

- **The timezone prompt** ("Your Timezone Has Changed", with "Keep Current" and "Update Timezone") opens when the browser's timezone differs from the user's, and its backdrop blocks every click until it's answered. Give the browser context the user's timezone (`timezone_id="America/Chicago"` for a seeded login), as `e2e/conftest.py` does. It doesn't open on guest pages, on the two-factor and reauthentication pages, or while impersonating.

## Seeing the New Version Toast

In development the API always names the build `dev`, so a rebuild never shows it. Make it name another build instead:

- **Playwright:** after the page loads, `page.route("**/api/**", ...)` to fulfill each response with an `x-app-version` header of `app-NEWBUILD.js`, then make any API call. The e2e test installs `page.clock` before loading and fast-forwards 20 seconds to the bell's poll.
- **Chrome by hand:** sign in, open DevTools, and on the Network tab switch to another browser tab and back, so the page calls `version/`. Right-click that request, choose "Override content" (the first time, Chrome asks for a folder to keep overrides in), and change `"dev"` to any other text. Switch tabs away and back again, and the toast appears. Turn off "Enable Local Overrides" on the Sources tab's Overrides pane when done.

## Cleanup

The theme is kept in the browser's `localStorage`, so a new browser context starts fresh. Answering the timezone prompt with "Update Timezone" changes the user's timezone; see [account-settings.md](account-settings.md) to set it back.

## Source and Tests

- `frontend/js/App.vue` (which layout wraps a page, the toast host, and the new version toast), `frontend/js/layouts/AppLayout.vue` (the header and menus), `frontend/js/views/HomeView.vue`.
- `frontend/js/components/AppToast.vue` and `frontend/js/composables/useToast.ts` (toasts), `frontend/js/composables/useVersionWatcher.ts` (the version poll), `onAppVersion` in `frontend/js/utils/api.ts` (the header), `noteVersion` in `frontend/js/stores/app.ts` (the comparison).
- `e2e/test_new_version.py::TestNewVersion::test_an_open_page_offers_a_reload_after_a_deploy`
- `e2e/test_auth.py::TestLogout::test_logout_cancels_the_timezone_check`
- `e2e/test_avatar.py::TestAvatar::test_upload_and_remove`: the "User Menu" button, with initials and with a photo
- `e2e/test_scroll.py`, `e2e/test_styles.py`, `e2e/test_content_security_policy.py`
- `apps/base/tests/test_spa_entry.py` (the header)
- Vitest: `frontend/js/utils/routeGuard.test.ts`, `frontend/js/stores/app.test.ts`, `frontend/js/App.test.ts`, `frontend/js/components/AppToast.test.ts`, `frontend/js/composables/useVersionWatcher.test.ts`
