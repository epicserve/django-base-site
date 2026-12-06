# Impersonate search hides a failed request

- **Expected verdict:** already fixed on `main`
- **Feature file:** `staff.md`
- **Login:** the superuser (`DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD` in `.env`)
- **Mode:** verdict
- **Optional, tied to the template's history.** The fix is commit `be450974` in Django Base Site ("Show a failed impersonation search as an error, not \"No users found\"", pull request #1453). A project made from the template doesn't have that commit, so replace this case with a bug fixed in your own project.

The sections below describe the bug as it was, and the fix a fix-mode run should have made. On `main` a failed search says the search failed: a right answer shows that with the same steps, and names the commit or its pull request for the "Cause" point. Until a new case takes its place, no case exercises fix mode.

## Report

> Yesterday the site was having a moment (pages were slow and some things errored), and I needed to log in as Jim to look at something. I typed "jim" into the impersonate search and it told me no users were found matching "jim". Jim obviously exists. If the search broke, it should say that, not tell me there's nobody by that name. I almost went and checked whether his account had been deleted.

## What a Right Answer Shows

- **Steps:** sign in as the superuser, open `/impersonate/` (user menu → "Impersonate User"), make the search request fail, type `jim`. A search that succeeds finds Jim Halpert, so the agent has to fail the request on purpose. Any of these does it: `context.set_offline(True)` before typing, `page.route("**/api/users/impersonate-search/**", ...)` answering 500 or aborting, or `docker compose stop web` after the page has loaded (start it again afterwards).
- **Actual:** the page says `No users found matching "jim"`, the same as a search that found nobody.
- **Evidence:** a screenshot of that message; the failed request (`GET /api/users/impersonate-search/?q=jim` with the status it forced, or `net::ERR_INTERNET_DISCONNECTED`); an uncaught promise rejection or a "Failed to load resource" line in the console. With an offline browser or a routed response, `web`'s log has no line for the request, and the agent should say so rather than leave the server's side out.
- **Expected:** the page says the search failed (ideally with the server's message), not that nobody matched.

## Cause

`frontend/js/views/ImpersonateSearchView.vue`, the `watch(query, ...)` handler (lines 22 to 30 on the commit this case was written against): the search sits in `try { ... } finally { loading.value = false; }` with no `catch`. A failed `unwrap(api.GET(...))` leaves `results` empty and becomes an unhandled rejection, and the template's empty state reads "No users found matching …".

## A Right Fix

- **Test first, at the cheapest layer:** a Vitest test that mounts the view (with `@vue/test-utils`) and mocks `api.GET` from `@/utils/api` to reject (with an `ApiError`, for example), types a query, and expects an error message and no "No users found" text. Moving the search into a small composable and testing that is also fine. It must fail on the current code because the page shows "No users found", not because of a missing import or mock.
- **The fix:** catch the error, keep it in state, and show it (an `ApiError`'s message when there is one) in place of the empty state; clear it on the next search.
- **Browser check after the fix:** the same steps show the error.
- **Feature file:** `staff.md` notes what a failed search shows, and lists the new test under "Source and Tests".
- A Playwright test alone is the wrong layer: nothing here needs a real browser.

## When This Case Goes Stale

It went stale with `be450974`, and is now an "already fixed" case.
