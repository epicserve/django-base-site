# CHANGELOG


## 2026-12-12

### Fixed

* `apps/base/tests/test_worktree_lock.py` failed now and then in CI with `rmdir: failed to remove '…/worktree-setup.lock.clearing.…': No such file or directory`. When a setup finds the lock's holder gone, it takes a marker before clearing the lock, so only one waiter clears it. The marker was a directory made with `mkdir`, and `ubuntu-latest` is now Ubuntu 26.04, whose `mkdir` is uutils'. When two calls race to make the same directory, it can tell both they succeeded (565 of 2000 tries in an `ubuntu:26.04` container; GNU `mkdir`, never), so two waiters cleared at once and the second one's `rmdir` failed. On a Mac or with GNU coreutils it couldn't happen. The marker is now a symlink made with `ln -s`, like the lock, which stays exclusive there. The test now also shims `mkdir` to succeed when the directory exists, so it fails on any machine if the lock counts on `mkdir` again.

## 2026-11-28

### Changed

* Each app imports only the apps below it, and `just lint` checks it with import-linter (item 7 of #1424). AGENTS.md's App Layers section has the layers and the rules. `apps.base` is the top layer: it holds the app-context, version, impersonation-banner and test-notification endpoints and the `seed` command, and it may import every app. What the other apps share moved to two plain Python packages beside `apps/`: `common/` (model, queryset and view mixins, ninja pagination, `require_authenticated` and `require_superuser`, email sending and its Celery task, timezone labels), which imports no app, and `testing/` (`BaseTest`, the `sign_in` helpers and the mail-outage helpers). In a project made from the template, change `apps.base.mixins`, `apps.base.ninja_pagination`, `apps.base.permissions`, `apps.base.utils.email`, `apps.base.utils.timezones` and `apps.base.tasks` imports to `common.…`, and `apps.base.tests` imports to `testing`. `require_org_selected` and `require_org_perm` now come from `apps.organizations.permissions`, and `send_email(category=...)` is `apps.notifications.email.send_email`. Other apps reach billing only through `apps.billing.access`.
* The email task is now `common.tasks.send_email_message` (it was `apps.base.tasks.send_email_message`). `config/celery.py` loads it by name, since `common` isn't a Django app. Restart the worker after upgrading, and let queued emails drain first: a message queued under the old name fails once the worker no longer registers it.

### Fixed

* Two `scripts/worktree setup` runs at once (parallel agents running `wt switch --create`) could still choose the same ports, after the lock added in the previous fix. The lock was a directory with the holder's PID written into it afterwards, and a waiter that read the holder's PID, was slow to check it, and found the holder gone deleted whatever lock was there by then, which could belong to a third setup that had taken it since. The lock is now a symlink whose target names the holder, so it never exists without its holder, and a waiter deletes a dead holder's lock only after taking a marker only one waiter can take and reading the lock again. `apps/base/tests/test_worktree_lock.py` runs six real setups at once three times with the lock's reads slowed down, and failed on the old lock in 5 of 5 runs. The Template workflow's check now runs its six setups three times.

## 2026-11-21

### Added

* `just verify` runs `just lint`, then pytest with `-x --ff -q`: it stops at the first failure and runs the last run's failures first. The two run one after the other, so the output reads top to bottom. AGENTS.md tells agents to run it before calling work done, and `just test_e2e` too when a change touches the SPA.
* `just test_js` runs the SPA's unit tests with `bun test`, which is built into bun, so it adds no dependency. The first ones cover `safeNextUrl()`, which keeps a `?next=` redirect on the site. A test goes beside its module as `<name>.test.ts`. `@types/bun` isn't installed, so `frontend/js/bun-test.d.ts` declares the parts of `bun:test` the tests use, and `vue-tsc` type-checks the tests. `just verify` runs it after pytest, and `just pre_commit` runs it too.
* `.claude/settings.json`, checked in, gives Claude Code permission rules for commands that destroy local data (item 8 of #1277). It refuses `docker compose down -v` (or `--volumes`), `docker volume prune`, `manage.py flush`, and `manage.py migrate --fake` (or `--fake-initial`), written with `./manage.py`, `python manage.py`, or through `docker compose exec`/`run`. It asks first before `just db_restore`, `scripts/worktree teardown`, `wt remove`, `wt merge`, the `just clean_docker_*` recipes, `docker volume rm`, `docker system prune`, `manage.py migrate <app> zero`, `dropdb`, a `DROP DATABASE` or `DROP SCHEMA`, and a force push to any branch. The rules match the command as written, so `sh -c '…'`, a flag before the subcommand (`docker --log-level error compose …`, `git -C . push`), a force push written as `git push origin +main`, and a command inside a `just` recipe or script get past them. It has no allow rules or hooks; formatting and linting stay in the Git hooks, which every agent runs. Personal settings go in `.claude/settings.local.json`, which `.gitignore` keeps out. Rule lists from all settings files merge, and a deny or ask rule wins over an allow from any file, so that file can add rules but can't lift these. New projects keep the file, and the install-script CI job checks that a new project's Git commits it and ignores `settings.local.json`.
* AGENTS.md has an Adding a Feature section (item 8 of #1277). It points at `apps/teams/` as the example to copy and lists what a feature usually needs: organization scoping, a permission check (`require_org_perm` or `has_org_perm`), `response=` schemas, the router in `config/api.py` and regenerated API types, the SPA route and settings tab, `NOTIFICATIONS_TARGET_MODELS`, `requires_feature` for paid features, `.env.toml` entries for new settings, and class-based pytest tests.
* When a signed-in user's session ends, because it expired or they signed out in another tab, their next API call sends them to sign in again, then back to the page they were on (item 7 of #1277). Before, the call failed with a 401 and the page stayed as it was until a reload. A 401 from `/api/` while the SPA thinks someone is signed in does a full page load of `/accounts/login/?next=<the page>&session=expired`, which shows "Your session has ended" above the form. allauth's `/_allauth/` 401s, which it sends on purpose while a two-factor code is pending, don't count. The issue asked for a toast, but the sign-in page has no toast host, so the message sits on the form, where it stays until they sign in.
* A Content-Security-Policy (item 6 of #1277), with Django's built-in CSP support. Browsers block anything it doesn't allow. It allows this site, Google Fonts, the media store's origin (Silo, S3 or another S3-compatible store, worked out from the media settings), `data:` images, and the inline theme script in `spa_shell.html` by a nonce; with `VITE_DEV_MODE` on, also the Vite dev server and its inline styles. The policy is `content_security_policy()` in `config/settings/_base.py`. `e2e/test_content_security_policy.py` loads the signed-out, signed-in and admin pages and fails on any violation. It shipped report-only in #1418 and is enforced since, because report-only had no endpoint to send reports to, so nobody would have seen them.
* Errors from Django and Celery go to Sentry when `SENTRY_DSN` is set (item 6 of #1277), tagged with `INSTANCE` as their environment. It's off while `SENTRY_DSN` is blank, the default, and the test, e2e, `api_types` and `deploy_check` settings keep it off even with a DSN in `.env`. Events leave out who the user is, their IP address, cookies, request bodies, and the values of local variables in a stack trace, and a test checks an error from a view arrives without them. `sentry-sdk` is a new dependency, so rebuild the image with `just build`.

### Changed

* Tests follow one set of rules, in AGENTS.md's Testing section, so the suite stays fast as it grows (#1411). Each behavior is tested at the cheapest layer that can observe it: Vitest for TypeScript and components, pytest with the Django test client for the server, and Playwright only for what needs a browser. A test class that uses the database subclasses `BaseTest` and builds its rows once, in `setUpTestData`, with the recipes in each app's `recipes.py` (`make_user`, `make_org`, `make_member`, `make_invite`, `make_team`, `make_subscription` and more); a guard test and Ruff's `PT009` and `PT027` keep out module-level test functions, `django_db` marks and `self.assertEqual`. Tests that aren't about signing in sign in with `BaseTest.sign_in()` (built on `apps/base/tests/sign_in.py`) or the e2e `sign_in` fixture, which uses the same helper, which build the session in-process, so 53 of the 76 Playwright runs no longer fill in the sign-in form. Checks that didn't need a browser moved to Vitest, the router guard became `guardRoute()` in `frontend/js/utils/routeGuard.ts` so each redirect is a unit test, and Playwright tests that share a page and change nothing became one test with a subtest per case. Two tests that passed with the code they test removed now fail without it.
* `just seed` builds its users, organizations, memberships, teams and invites with the same recipes the tests use (`make_user`, `make_org`, `make_member`, `make_team` and `make_invite`), passing `update=True` so it can rerun. Every app's recipes live in `apps/<app>/recipes.py`, not under `tests/`, so the command can import them. Seeded data and test data can no longer drift apart, and `seed.py` lost about 50 lines.
* `just test_js` runs Vitest instead of `bun test`, so it can mount Vue components (with `@vue/test-utils` and happy-dom) as well as test plain functions. Tests still go beside their module as `<name>.test.ts`, and import from `vitest` instead of `bun:test`; `frontend/js/bun-test.d.ts` is gone. `vitest`, `@vue/test-utils` and `happy-dom` are new dev dependencies, so run `just build` after pulling.
* Email goes out from the Celery worker instead of the request or task that sends it (item 4 of #1277). `send_email()` and allauth's emails (`AccountAdapter.send_mail`) render the message, then `queue_email()` queues its strings for `apps.base.tasks.send_email_message`, which retries SMTP, socket and SES errors with backoff: up to 8 times, over up to about 20 minutes. A project made from this template must run a Celery worker in production for email to go out; `compose.yml`'s `worker` service already does locally. A worker started before this change discards the new task as unregistered, so restart it after pulling (`docker compose restart worker`), and in production deploy the worker with or before the web process. Test and e2e settings run Celery tasks eagerly, so `mail.outbox` assertions work unchanged. The superuser's test email now says it was queued, since it hasn't been sent yet when the page answers.
* With DEBUG off, the site redirects plain HTTP to HTTPS, sends its session and CSRF cookies over HTTPS only, and sends an HSTS header for one year (`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS`). All four were off, so unless a project had turned them on itself, a browser sent the session cookie over any request that went out without TLS. Each can be set in the environment and is declared in `.env.toml`, and with DEBUG on, as in local dev, they stay off. A production deploy that serves HTTPS through a proxy setting `X-Forwarded-Proto`, in front of the shipped `gunicorn.conf.py`, needs nothing set: gunicorn trusts that header (`forwarded_allow_ips`), so Django sees the request as HTTPS. Under another server, or a gunicorn that doesn't trust the proxy, set `SECURE_PROXY_SSL_HEADER=on` (only behind a proxy that overwrites the header), or every request redirects to itself. A deploy without TLS, such as a staging site, has to set `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, and `CSRF_COOKIE_SECURE` to `off` and `SECURE_HSTS_SECONDS=0`. django-alive's `/-/alive/` and `/-/health/` aren't redirected, so health checks over plain HTTP keep working. HSTS covers only the site's own host: `SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD` stay off until a project sets them for its own domain. The test and e2e settings pin all of these off, since the test client and the live server speak plain HTTP.
* TypeScript is upgraded from 5.9.3 to 6.0.3, the last release before the Go port (7) and the last with the JavaScript compiler API that `openapi-typescript` and `vue-tsc` need. The generated API types don't change, and `tsconfig.json` uses nothing 6.0 deprecates. `openapi-typescript` 7.13.0 still declares `typescript: ^5.x`, and `just lint_api_types` fails if a TypeScript update changes its output. Run `just build` after pulling, so the `frontend` container's `vue-tsc` uses it.
* django-ninja is upgraded from 1.6.3 to 1.8.0, and epicenv from 1.6.2 to 1.6.3, along with the `uvx epicenv@…` pins in `scripts/start_new_project` and the `just create_env` recipe. Dates in `[tool.uv.exclude-newer-package]` had held both back: each was added to take one release before it was 7 days old, and kept blocking every release after it. The entries are gone, and a comment on `exclude-newer` says to remove such an entry once its release is 7 days old. Run `just build` after pulling.
* Signing in with a password, a passkey, or a two-factor code no longer fetches `/api/app-context/` just before the full page load that ends it. The new page fetches it for the signed-in session, so the page load threw the first one away. The page load stays, so nothing from the signed-out session lingers. e2e tests count the requests for each way of signing in. The e2e test for the passkey autofill race held that request to keep the login page open after sign-in; it holds the home page's load instead, so it still fails if sign-in stops waiting for the passkey options request.
* Organization members and invites have a `role`, `owner` or `member`, instead of an `is_owner` flag (item 5 of #1277). Every check asks for a permission the role grants, never for ownership, through one helper: `require_org_perm(request, OrgPerm.MANAGE_MEMBERS)` in ninja routes, `has_org_perm()` elsewhere, and `appStore.can('manage_members')` in the SPA. The four permissions (`manage_settings`, `manage_members`, `manage_teams`, `manage_billing`) all go to owners, so who can do what hasn't changed; a project adds a role by granting it a subset in `apps/organizations/roles.py`. The members and invites API take and return `role` instead of `is_owner`, app-context's `org` has `role` and `permissions` instead of `is_owner`, and the store's `isOwner` is gone. Giving, changing or removing a role takes every permission the role grants, so a role a project adds to manage members can't make owners. Trial and payment emails go to the members who can manage billing. The Members tab's role badges read Owner and Member, in Title Case like the app's other badges.
* Inviting someone to an organization is limited to 30 invites an hour and 100 a day for each user (item 7 of #1277), with django-ninja's throttling. Each invite emails whatever address the sender typed, and anyone can sign up and create an organization, so the API could be used to send spam. Past the limit, `POST /api/organization-invites/` answers 429 with a `Retry-After` header, and the Invite by Email dialog shows "Too many requests." The rates are `INVITE_THROTTLES` in `apps/organizations/api.py`. Throttling counts in the default cache, Redis, so it holds across gunicorn workers.
* `just clean_docker_containers` kills and removes only this checkout's containers, found by their Compose project label, and leaves other projects' and other worktrees' alone. It used to kill and remove every container on the machine. `just clean_docker_images` (and `just clean_docker_volumes`, which runs it) run it first, so they no longer kill other projects' containers either. They remove the images by name, though, and every worktree's stack uses the same images, so `docker rmi` now refuses while another checkout's containers use them: stop that stack first.
* Each app's migrations are recreated as a single `0001_initial` (#1410), so a new project's first `migrate` creates its tables in one step per app instead of replaying the template's history: 15 migration files are now 5, and the 621-line timezone choices migration is gone. A database that has applied every old migration needs nothing: Django sees each `0001_initial` as applied, and the rows for the deleted migrations do no harm. A database that is behind, such as one from before members had a `role`, doesn't match the new `0001_initial`s; recreate it, or migrate it on the previous release first.

### Removed

* model-bakery, a dev dependency nothing used: tests build their data with each app's recipes (`apps/<app>/recipes.py`).
* django-test-plus: no test used its helpers, and its assert helpers break the bare-`assert` rule. `BaseTest` now subclasses Django's `TestCase`.
* ruff-lsp, which nothing used and Ruff's own `ruff server` replaces, and ipdb, which nothing used.
* The placeholder `add` Celery task in `apps/base/tasks.py`.
* The `[tool.bandit]` block in `pyproject.toml`. Nothing read it: bandit isn't installed, and Ruff's `S` rules run its checks.
* `Organization.is_owner()`, `.owners` and `.regular_members` (use `has_org_perm()` and `members_with_perm()`), and `require_org_owner` (use `require_org_perm`). Two unused pieces that read ownership are gone too: `OrganizationForm` and the `get_org_js_object` template tag.
* Member search on the Members tab, and the routes that reached users outside the organization by id: `GET /api/organization-members/search/`, `POST /api/organization-members/` (the SPA never called it), and the `invitee` field of `POST /api/organization-invites/`. Invite people by email; they join when they accept. `MemberIn` and `MemberSearchOut` are gone from the generated types, and an invite's `invitee_email` is required.

### Fixed

* Saving an organization invite that already exists no longer fails with "There is already a pending invitation". The duplicate check in `OrganizationInvite.clean()` counted the invite itself.
* A built SPA (production, and the e2e suite) loads its stylesheet. `{% vite_asset 'js/app.ts' %}` emitted only the entry's script, and in a build the CSS that `app.ts` imports is a separate file no script loads, so every page rendered without Tailwind's styles. The Vite dev server injects the CSS from the script, which is why it only showed up in a build. The tag now links the entry's CSS, and that of the chunks it imports, before the script, as Vite's backend integration guide describes. An e2e test checks a Tailwind style on the built page. Until now the e2e suite ran against unstyled pages, so it never saw that `TimezoneDetectModal` opened on every signed-in page: Playwright's browser runs in UTC, and the e2e users are on `User.timezone`'s default, `America/Chicago`. With styles, the modal's backdrop took every click and failed 18 tests, so the e2e browser now runs in that timezone.
* A mail server that's down no longer turns these into failures, because sending moved to the Celery worker. Each has a test that fails on the old code:
  * Inviting someone answered with a 500, though the invite had been saved.
  * Signing up and requesting a password reset answered with a 500.
  * A Stripe webhook for a canceled subscription or a failed payment answered with a 500 after it had already added the owners' in-app notification. Stripe redelivered the event, and each delivery added another notification.
  * The daily trial-ending check stopped at the first failed email. That subscription never got its email, and every one after it in the run got no reminder at all, because the next day's run is outside the reminder window.
* `.env.toml` gives `DB_SSL_REQUIRED` and `VITE_DEV_MODE` boolean defaults (`false`, `true`) rather than the strings `"false"` and `"true"`, and says in their help text how DEBUG changes them. A test checks that every default in `.env.toml` is a value of its variable's type.
* Opening a page in the SPA starts it at the top. It kept the previous page's scroll position, so a page could open partway down. Back and forward still return to where you were, a link to a hash scrolls to its element, and a change to the query alone, such as a filter, leaves the scroll where it is. `App.vue`'s page transition keeps the old page on screen until it has faded out, so the router waits for the new page to mount before it scrolls: on the old one, a saved position can be out of reach and a hash's element isn't there yet. e2e tests cover each case.
* Field errors belong to their inputs. While a field shows an error, its input has `aria-invalid="true"` and an `aria-describedby` that names the message, so screen readers announce the input as invalid and read the error with it. That covers `FormField` and the fields built by hand: Email on the email page, the invite's Email Address, the team's Name and Members, and the new organization's Name and Account Name. `ComboboxTagsInput` takes an `error-id` for this. An e2e test shows an error on each. AGENTS.md says how to build a field.
* Creating an organization checks what it's sent. Submitting the form blank created an organization with no name or account name, and every page then failed for its members with `Missing required param "slug"`. An account name that was already taken, longer than 40 characters, or made of anything but letters, numbers, underscores and hyphens answered with a 500. Now each shows an error under its field and nothing is saved. Spaces around either value are trimmed, so a name of only spaces counts as blank, and two people creating the same account name at once both get the "already taken" error rather than a 500 for one of them. An account name may match a user's username, though `Organization.clean()` forbids that in the admin: sign-up makes the username from the email address, so acme@example.com couldn't otherwise create Acme. The billing email update (`PATCH /api/organization-settings/update_settings/`) rejects an address that isn't valid instead of saving it. An organization already saved with a blank account name still breaks the SPA for its members; give it one in the Django admin.
* Signing in no longer follows a `?next=` that leads to another site when it has a tab or newline after its first slash. Browsers drop those characters from an address, so `/accounts/login/?next=/%09/evil.example` sent you to `evil.example` once you signed in. `safeNextUrl()` now reads the value the way a browser does and keeps it only if it stays on the site. A unit test covers the variants, and an e2e test signs in with one.
* On a phone, the two-factor code fields, at sign-in and when setting up an authenticator app, bring up the number pad. They asked for it with `inputmode="numeric"`, but `FormField` put any attribute that isn't one of its props on its wrapper `<div>`, so phones showed the full keyboard. `FormField` now puts those attributes on its `<input>`. That includes `class`, which now styles the input rather than the wrapper; no field in the template passes one. The sign-in field takes a recovery code too, and allauth's recovery codes are digits as well. An e2e test checks both fields.
* A profile photo can be chosen with the keyboard. The Change Profile Photo dialog's file input was `display: none`, which Tab skips, so only a mouse could reach Choose an Image. The input is now visually hidden instead (`sr-only`): Tab reaches it, the Choose an Image button shows a focus ring while the input has keyboard focus (not after a mouse click), and Enter or Space opens the file chooser. An e2e test chooses an image with each key.
* A demoted owner no longer keeps the owner menus and settings links until they switch organizations or sign in again. The session cached `is_owner` when the organization was selected, and app-context served that copy; it now reads the role from the database on every load.
* Anyone could look up any user's email address. Signing up and creating an organization makes you its owner, and the Members tab's search matched every active user's name, username and email and returned their email. Adding a member or inviting one by user id returned the email too, so counting through ids found every one, and adding a member that way put the user in your organization without an invite. All three are gone (see Removed). `apps/organizations/tests/test_member_privacy.py` fails on the old code.
* An organization can't lose its last owner. The API let the last owner demote themselves (the Members tab disables Change Role on your own row), which left nobody who could manage the organization, its members or its billing. More generally, a role change that would leave one of the role's permissions with nobody to hold it gets a 400 that says which, because giving a role takes every permission it grants, so nobody could ever be given that permission again. The check locks the organization's members, so two owners demoting each other at once can't both succeed.
* The teams API checks a team's name. It saved a blank name, which only the SPA refused, and answered a name already used in the organization, or one over 100 characters, with a 500. Each now gets an error under the Name field and nothing is saved. Spaces around a name are trimmed, and a rename with an invalid member list no longer saves the new name before failing.
* Screen readers announce the close button in every modal as Close. It held only an icon and had no name.

### CI

* The Tests and E2E jobs run on the runner instead of in the Docker images, which replaces the image cache added earlier in this release. Building the web image took 3–6 minutes whenever `uv.lock` changed, as every Dependabot PR does, and with uv's cache installing the same packages takes seconds. The E2E job installs Playwright's Chromium itself. The Template workflow, now the only one that builds and boots the images, runs on a pull request only when it changes a file that job checks, and on every push to `main`.
* The pytest and Playwright steps run on every core of the runner with pytest-xdist (`-n auto`), a new dev dependency. The Playwright suite takes about 37 seconds instead of 60. Running in a different order showed that `config/urls.py` imported the debug toolbar whenever DEBUG was on, even when the toolbar wasn't installed, so a test that turned DEBUG on and loaded the URLconf first broke every request after it; it now checks that the toolbar is installed.
* CI caches what it builds between runs. The Tests and E2E jobs build the images with `docker/bake-action` and keep their layers in GitHub Actions' cache (the Tests job writes it, the E2E job only reads it), and the Lint job caches uv's downloads. With a warm cache, building the images takes about a minute instead of 3–4, installing Python packages in the Lint job takes a second instead of 90, and a run takes about 3m40s instead of 5m20s. Both pytest steps list their 15 slowest tests (`--durations=15`).
* The Tests job runs `just test_js`, so the SPA's unit tests run on every push and pull request.
* Jobs install `just` with `extractions/setup-just` instead of `just.systems/install.sh`. With no version given, the script looked up the latest release through GitHub's API without authenticating, and runners share that API's rate limit, so jobs failed at random with a 403.
* Every action is pinned to a full commit SHA, with its release in a trailing comment, as GitHub's security hardening guide recommends. Dependabot updates both.
* Dependabot no longer proposes TypeScript 7. It's the Go port and has no JavaScript compiler API, which `openapi-typescript` (`just generate_api_types`) and `vue-tsc` (`just lint_ts`) both load, and 7.0.2 crashes both.
* Dependabot's uv updates wait until a release is 7 days old (`cooldown`), like uv's `exclude-newer = "P7D"`, so they stop proposing releases uv won't lock yet.
* `just lint`, and so CI's Lint job and the pre-push hook, runs Django's deployment checks: `just lint_deploy` runs `manage.py check --deploy --fail-level WARNING` with DEBUG off and no `.env`, so the HTTPS defaults can't quietly regress. Its settings, `config.settings.deploy_check`, silence only `security.W005` and `security.W021`, which ask for HSTS `includeSubDomains` and `preload`. Both reach every subdomain of a project's domain, which the template can't know about, and getting off the preload lists takes months. `check --deploy` in a real deploy still shows them.
* The install-script job checks that `just clean_docker_containers` removes the new project's containers and leaves a container from outside it running.

* The e2e test that signs in with a two-factor code no longer fails now and then. allauth accepts only the current 30-second window's code, and the test made its code whenever it reached the form, so a code made just before a window ended was rejected if the server checked it in the next one. `current_totp_code()` in `apps/accounts/tests/totp.py` waits for the next window when the current one has less than 5 seconds left, and the MFA unit tests use it too.
* The e2e test that chooses a profile photo with the keyboard no longer fails now and then (about 1 run in 70, on `main` too). Playwright starts catching file choosers when something listens for them, without waiting until it does, so a chooser opened right after `expect_file_chooser()` sometimes went unseen. The test now listens from its start: it passed 400 runs in a row, where the old one failed 3 in 200.

## 2026-11-16

### Changed

* The whole SPA is TypeScript, which finishes the typed API contract (#1377). Every module under `frontend/js/` is `.ts`, every component is `<script setup lang="ts">`, and `frontend/tsconfig.json` no longer allows JavaScript, so `vue-tsc` in `just lint` checks every API call and template against the backend's types. A test fails on a `.js` module or a component without `lang="ts"`. A project made from this template has to convert its own `.js` and untyped `.vue` files before it takes this change.
* The SPA's entry is `frontend/js/app.ts` (it was `app.js`) in the Vite config, `layouts/spa_shell.html`, and the manifest lookup behind `/api/version/`. A test keeps the three in step; a mismatch would quietly stop the "new version available" check.
* Components read the app store with `useAppStore()`. The app no longer provides it, so `inject('appStore')` returns `undefined`.
* `getAllResults()` takes a function that fetches one page, such as `(page) => unwrap(api.GET('/api/teams/', { params: { query: { page } } }))`, instead of a URL. `ManageTeamsApp` and `ManageOrganizationApp` no longer take URL props (`team-list-url`, `organization-member-list-url`, `organization-invite-list-url`); they call the API themselves.
* `ComboboxTagsInput` and `SearchableSelect` take a `create` function in place of a `create-url`. `SearchableSelect` loads options asynchronously only through `loader`; its `url`, `value-field`, and `label-field` props are gone.
* `just generate_api_types` leaves a request-body field optional when the backend gives it a default (`TeamIn`'s `members`, `InviteIn`'s `is_owner`). openapi-typescript made every such field required. An object schema that lists no properties, such as allauth's WebAuthn options and credentials, is now `Record<string, unknown>` rather than `Record<string, never>`, which nothing could be assigned to.

### Removed

* The untyped API helpers `get`, `post`, `patch`, `put`, and `del` in `frontend/js/utils/api.ts`. Use `api` with `unwrap()`.

### Fixed

* Playwright's headless Chromium no longer crashes at launch in the dev image, which failed the e2e run it was part of. Playwright is upgraded from 1.59.0 to 1.64.1. Its old Chromium 147 added `DBUS_SESSION_BUS_ADDRESS` and then `FC_FONTATIONS` to its own environment, the second after its threads had started, and on the image's glibc 2.36 adding it freed the old environment while another thread could still be reading it: 36 of 2,000 launches segfaulted in a stress test. Chromium 156, in Playwright 1.64.1, sets `FC_FONTATIONS` before its threads start, and none of 2,000 launches crashed. `e2e/conftest.py` also sets both variables before Playwright starts, so Chromium only overwrites them, which keeps a stack still on the old image from crashing; an e2e test checks that the Playwright driver, which hands its environment to Chromium, starts with them. Run `just build` after pulling to get the new Playwright and Chromium.
* certifi is upgraded from 2026.4.22 to 2026.10.23, past 2026.10.18, the first release that no longer bundles the emSign root CAs whose intermediate CA keys were compromised.
* The notification bell and the notifications page name the person who triggered a notification by their full name. They showed the username, because they read first and last names that a notification's actor doesn't have. `userFullName()` now requires both names, so the type check rejects an object without them.
* Unchecking "Allow this passkey to sign me in without a password" adds a two-factor passkey. It added a passwordless one anyway: the SPA sent `passwordless=false`, and allauth treats the parameter as on whenever it's present. An e2e test adds a passkey each way with Chromium's virtual authenticator.
* Creating an organization makes it primary only if you have no primary organization. It always made the new one primary without clearing the old, so you had two, and sign-in picked one of them.
* Signing in with a password right after the login page loads no longer signs you straight back out. The passkey autofill's options request can start an anonymous session to hold allauth's WebAuthn challenge, and when its response arrived after the sign-in response, that session's cookie replaced the signed-in one. Sign-in now waits for that request to finish. It showed up as e2e tests failing at random on a slow CI runner.
* Opening, deleting, or bulk-changing notifications on the notifications page updates the unread count on the bell and the Unread tab straight away. It changed only on the next 20-second poll. Marking a notification unread no longer pops it up as a new one on that refresh. The page's list also follows what you change from the bell in the header, and shows a new notification when the bell's poll finds it; it stayed as it was until you reloaded.
* Form labels name their inputs, so screen readers announce them and clicking one focuses its input. That covers `FormField` and the Email, Timezone, team Members, and test-notification Recipient fields. `TimezoneSelectApp`, `SearchableSelect`, and `ComboboxTagsInput` take an `input-id` for a `<label for>`. "Profile Photo" on the account page is a heading, since it names no single input.
* `docs/billing.md` names `appStore.featureValue()`; it named a `featureLimit()` that doesn't exist.


## 2026-11-14

### Added

* Each git worktree can run its own Docker stack beside the main checkout's. [Worktrunk](https://worktrunk.dev) hooks in `.config/wt.toml` run the new `scripts/worktree`. `wt switch --create <branch>` copies the main checkout's `.env` into the new worktree with its own `COMPOSE_PROJECT_NAME` and the first free port above each default (8001, 3001, 5433, and so on), plus a `SITE_DOMAIN`, `MEDIA_S3_URL_ENDPOINT_URL`, and session cookie name to match. A port counts as taken when another worktree's `.env` uses it, a Docker container publishes it, or something listens on it. It then copies the main checkout's Postgres and Silo volumes, so the worktree starts with the same logins, organizations, and uploads. `wt remove` (and `wt merge`) deletes the worktree's containers, volumes, and network before the worktree itself. `scripts/worktree copy-data` refreshes a worktree's data from the main checkout, and `scripts/worktree urls` lists its ports. Worktrunk puts worktrees beside the main checkout (`../<repo>.<branch>`), so editors, searches, and the Docker build context in the main checkout never see them. A worktree of a branch made before this change is skipped until the branch is rebased onto `main`.
* The SPA has a typed API contract, so a wrong API call fails `just lint` instead of showing up at runtime (#1377, the first of two PRs). `just generate_api_types` exports the django-ninja and django-allauth OpenAPI specs and writes TypeScript types to `frontend/js/api/`, which are checked in. It runs under `config.settings.api_types`, which turns billing on and pins allauth to its browser client, so the types don't depend on anyone's `.env`, and it needs no server or database. `just lint` now fails when the checked-in types don't match the backend, then type-checks the SPA with `vue-tsc`, so removing a field from a ninja schema breaks lint where the SPA reads it.
* `frontend/js/utils/api.ts` is the new API client: openapi-fetch over the generated types, with `unwrap()` for the response body and an `ApiError` (with `response` and `data`) for non-2xx responses. openapi-fetch accepts request bodies with keys the endpoint doesn't take, so a stricter type layer on top rejects them; that's what catches c571d009, which sent the mark-as-primary body with PUT. `frontend/js/utils/api.type-test.ts` pins c571d009 and f3a484a1 (reading `err.status` instead of `err.response.status`) as `@ts-expect-error` lines that `vue-tsc` checks. The app store, the allauth calls, the invite page, and the profile photo uploader are TypeScript now; the rest of the SPA keeps the old untyped helpers until the second PR converts it. Oxlint bans `any`.
* `/api/app-context/`, `/api/version/`, and the two test-notification routes declare response schemas, and a test fails for any ninja route without one. A signed-out `/api/app-context/` now includes `debug: false`.
* An e2e test uploads and removes a profile photo.

### Changed

* `compose.yml` services no longer set `container_name`, so Compose names the containers (`django-base-site-web-1` rather than `web`); use `docker compose exec web ...` rather than `docker exec web ...`. Every port published on the host is now a `HOST_PORT_*` variable that defaults to the old port (`HOST_PORT_WEB`, `_VITE`, `_DB`, `_SILO`, `_SILO_CONSOLE`, `_MAILPIT`, `_MAILPIT_SMTP`, `_DEBUGPY`), so the main checkout's stack runs exactly as before. The Vite dev server's origin and Django's `VITE_SERVER_PORT` follow `HOST_PORT_VITE`, and `.env` can set `SESSION_COOKIE_NAME`. The test settings pin both, so tests don't depend on a worktree's ports.
* `AvatarCropper` no longer takes an `upload-url` prop; it posts to `/api/avatar/` itself.
* After pulling, run `just build` so the frontend container gets TypeScript, `vue-tsc`, and `openapi-typescript`, which `just lint` now uses.

### Fixed

* `just build` works whether the stack is up or down, and collects static files from the image it just built. It ran `collectstatic` with `docker compose exec web`, which fails when `web` isn't running, and otherwise runs in the container started from the previous image, so the static files came from the old package versions. It now runs it in a one-off container from the new image. It also removes the `frontend` container first, so the `node_modules` volume can always be deleted and refilled from the new image. Before, a `frontend` container, even a stopped one, kept the volume in use, and `|| true` hid that, leaving the old packages in place.
* `just upgrade_all_packages` stops only this project's containers, with `docker compose down`. It used to stop and delete every container on the machine, other projects' included.
* `just upgrade_python_packages` upgrades again. It runs `uv lock --upgrade`, or `--upgrade-package` for each package named, in a one-off web container with a writable uv cache, so the stack doesn't need to be up, and the next `just build` installs the new versions. It ran `uv sync` with `docker compose exec web`, which hasn't worked since the containers began running as your user (uv couldn't create its cache or write to the root-owned `/opt/venv`). Even before that, `uv sync` only installs what `uv.lock` already pins, so it upgraded nothing, and packages named on the command line were upgraded with `uv pip install --upgrade` and then rolled back by the `uv sync` after it.


## 2026-10-31

### Added

* `just seed` (the new `seed` management command) fills a dev database with known logins, so a developer or an agent can sign in and check a UI change without clicking through signup and invites first (#1365). The cast comes from The Office and Parks and Recreation: the superuser (Leslie Knope: superuser and staff, owner of Pawnee Parks and Recreation), `owner@example.com` (Michael Scott: owner of Dunder Mifflin, member of Pawnee), `member@example.com` (Dwight Schrute: member of Dunder Mifflin), and `user@example.com` (Ryan Howard: no organization, with a pending invite to Dunder Mifflin). Everyone but the superuser uses the password `dev-password`. The superuser is the `DJANGO_SUPERUSER_*` account in `.env`, the same one `just create_superuser` makes, so its password is never the shared one, and the command prints its email but never its password. Dunder Mifflin gets 18 more members and Pawnee the Parks crew, on reserved `.example` email domains; there are three teams; and Dunder Mifflin has a pending invite for Holly Flax (no account) and an expired one for Todd Packer. The command prints the logins and each invite's accept URL, since seeded invites send no email. It refuses to run unless `DEBUG` is on, against a database that isn't local (so a `.env` pointed at a shared, staging or production database can't get a superuser and logins with a well-known password), when the `DJANGO_SUPERUSER_*` values are blank or their email belongs to another user, and while migrations are still pending (the web container runs `migrate` on startup, so `just seed` could otherwise race it). Rerunning it restores the seeded rows, resets their passwords and the superuser's flags, and removes any MFA authenticators (TOTP, passkeys, recovery codes) from the seeded logins, so the password alone always signs in. Otherwise it never deletes anything created by hand: team members are only added, a user's primary organization is only set when it's missing, and an invite whose invitee has since joined is skipped.
* A `run-app` project skill (`.agents/skills/run-app/`) walks an agent through starting the stack, waiting for the API, running `just seed`, picking a login, and signing in with Playwright to check a change. It also shows how to test passkeys with a virtual WebAuthn authenticator.
* The Django Debug Toolbar is off until you turn it on, so its handle no longer sits on the right edge of every page. Use **Debug Toolbar** in the user menu (shown only when `DEBUG` is on) and the page reloads with it. The choice is a `debug_toolbar` cookie that `apps.base.debug_toolbar.show_toolbar` checks on top of the toolbar's own `DEBUG` and `INTERNAL_IPS` rules, so there's no setting to change. Turning it on also expands it if you'd collapsed it earlier. `/api/app-context/` reports `debug` so the SPA knows whether to offer the toggle.

### Changed

* `.env.toml` fills `DJANGO_SUPERUSER_USERNAME` / `_EMAIL` / `_PASSWORD` when `just create_env` runs: from the 1Password item `op://Private/django-admin` (via epicenv's 1Password initializer) when the `op` CLI is signed in, and otherwise with the fallbacks `admin` / `admin@example.com` / `dev-password`, which is what CI gets. They used to be blank, so `just init` skipped creating a superuser until you set them.
* The home page has a new design. It greets you by first name and pictures the stack as a tower of colored blocks: Services, Django & API, Sign-In & Security, Teams & Billing, and Vue Front End, with an empty "Your App" block on top. Below it, "What's in the Box" says what each block includes, now covering notifications and Stripe billing too. The blocks drop into place once per page load (not at all when the browser asks for reduced motion), and pointing at a block or its row slides that block out of the stack. The page links to the docs, to the Django admin for staff, and names the file to replace, `frontend/js/views/HomeView.vue`.
* Labels across the SPA are Title Case: headings, buttons, links, form labels, badges, and icon-button `aria-label`s, such as "Sign In with a Passkey", "Accept Invitation", "Mark All Read", and "Past Due". The example billing feature labels, the notification channel labels, and the timezone labels ("Arizona (No DST)") follow suit. Descriptions, help text, toasts, and error messages stay in sentence case. "Re-send Verification" on the email settings page is now "Resend Verification". AGENTS.md records the rule.
* The SPA and the email confirmation message spell it "email", never "e-mail", so the email settings page now says "Add Email Address" and "Email".
* The site uses one sans-serif typeface. The Fraunces serif is gone from the home and pricing page headings and from the Google Fonts request; headings use IBM Plex Sans, which now also loads weight 700.
* Impersonating a user shows a slim banner above the main navigation instead of django-hijack's pop-up. It names the user with their avatar and email, in the same soft blue strip as the trial-ending banner, with the standard outlined gray "Stop Impersonating" button. Its × hides it until the next impersonation starts, even one of the same user: the choice is kept in the session, which Django flushes whenever impersonation switches users. The new `POST /api/impersonation/hide-banner/` endpoint records it, and `/api/app-context/` reports it as `user.impersonation_banner_hidden`. `HIJACK_INSERT_BEFORE = None` turns off django-hijack's injected notification.

### Fixed

* The login page no longer opens the browser's passkey dialog on every visit. It called `navigator.credentials.get()` with no mediation as soon as it loaded, which in Chrome shows a modal dialog that blocks the page, so the password form couldn't be used until the dialog was dismissed. Passkeys are now offered through the email field's autofill (`mediation: 'conditional'`, `autocomplete="username webauthn"`) where the browser supports it. The "Sign In with a Passkey" button cancels that request and opens the dialog, and the autofill offer comes back if the dialog is cancelled.
* The Members and Teams settings tabs now list everything. The API pages these lists (`DEFAULT_PAGE_SIZE`, 50 rows), but the tabs read only the first page, so members, invites, and teams past the 50th were silently missing, as were members in the team editor's member picker. They now load every page with the existing `getAllResults` helper.
* Expired invites are labelled "Expired" in the Members tab instead of "Pending". The invite list API now includes `is_expired`.
* Non-owners who open an organization's settings URL are sent home. Every settings tab's API is owner-only and only owners get the Settings link, but typing the URL showed a member an empty "No members." table and an invite form. The settings routes are now `ownerOnly`, alongside the router's existing `staffOnly` and `superuserOnly` guards.
* The Members tab names invitees who already have an account. The invite list API returned `invitee` as a user id, but the tab rendered it as a user, so those invites showed an avatar with a blank name. `invitee` is now the user (`id`, `username`, names, `email`, `avatar_url`), like a member's `user`; creating an invite still takes the id.
* The accept-invite page and the payment-failed email no longer double the period after an organization name that ends in one ("invited you to join Acme Inc.."). The email uses a new `sentence_period` template filter, the counterpart of the frontend's `sentencePeriod` helper.
* Logging out no longer logs a `TypeError` from the timezone check. The check waits until the browser is idle, which can be after logging out has cleared the user. It's now cancelled when the layout unmounts, and returns early if there's no user.

### Removed

* The `create_fake_users` and `add_random_members` management commands. `create_fake_users` imported `faker`, which was never a dependency, so it failed with `ModuleNotFoundError`; `ty` didn't flag it because unresolved imports are ignored. `add_random_members` picked random users without excluding existing members, so it raised `IntegrityError` on the organization/user unique constraint as soon as it picked someone twice, and on every rerun. `just seed` replaces both.

### CI

* A new test loads every `apps.*` management command, so a command that imports a package missing from the lockfile fails the Tests job instead of failing only when someone runs it.
* The install-script job now runs `just seed` twice in the generated project and signs in through allauth's headless API as `owner@example.com` and as the superuser from the generated `.env`. That covers the recipe, the compose command prefix, `DEBUG` being on in the generated `.env`, and the superuser fallbacks reaching the seed.
* New e2e tests cover the fixes above: the settings tabs list more than a page of members, invites, and teams; expired invites show the Expired badge; non-owners are redirected from settings; invitees with an account are named; an organization name ending in a period isn't given a second one; logging out cancels the pending timezone check, which throws nothing even if it runs anyway (idle callbacks are held until the page unloads); and the login page requests passkeys through autofill (checked with a stand-in for the WebAuthn API that records each request).


## 2026-10-17

### Fixed

* `just clean_extra_files` no longer lingers in new projects, where it was listed by `just -l` and failed when run (`rm: cannot remove 'scripts/start_new_project'`). It moved from the `justfile` to the template-only `config/template.just`, which the justfile loads with `import?` and the recipe deletes as its last step.
* New projects no longer install the docs site's dev dependencies (`zensical`, `mkdocs-linkcheck`, and their transitive packages such as `aiohttp` and `pymdown-extensions`) into their dev image. `clean_extra_files` now removes them from `pyproject.toml` and `uv.lock` with `uv remove --dev --no-sync`, before deleting anything else, so a missing `uv` (already a documented prerequisite) leaves the tree untouched. `uv remove` re-locks under the project's rolling `exclude-newer = "P7D"`, so a package released in the last 7 days can resolve to its previous version in a brand-new project until Dependabot bumps it.
* Comments and help text in new projects no longer point at files they don't have: the `DJANGO_SUPERUSER_PASSWORD` help text in `.env.toml` referred to `README.md` (it now points at the `create_superuser` recipe), and `PlanCard.vue` referred to `docs/billing.md` (it now links the hosted billing guide).

### CI

* The install-script job now checks that the generated project's `pyproject.toml` and `uv.lock` no longer list the docs dependencies, that `uv lock --check` passes, and that no file in the project refers to a template-only file (`README.md`, `docs/`, `clean_extra_files`, `scripts/start_new_project`, and so on).


## 2026-10-15

### Fixed

* Projects created with `scripts/start_new_project` now keep their CI and Dependabot config (#1358). `just clean_extra_files` used to delete all of `.github/`, so every new project started with no CI and no dependency updates, and the shipped `/weekly-maintenance` skill had no Dependabot PRs to work on. It now deletes only the template-only workflow.
* `AGENTS.md` in a new project no longer points at things the project doesn't have. It linked to `docs/debugging.md` (deleted with `docs/`; the links now go to the hosted debugging guide), documented the `just docs*` recipes, and said to run `just init` "after `scripts/start_new_project`". Template-only content now sits between `<!-- template-only:start -->` / `<!-- template-only:end -->` marker lines, which `clean_extra_files` strips.
* The `just docs`, `docs-build`, `docs-lint`, and `lint_docs` recipes no longer linger, broken, in new projects. They moved from `config/base.just` to `config/docs.just`, which the justfile loads with `import?` and `clean_extra_files` deletes along with `zensical.toml`.

### CI

* The CI workflow is split. `.github/workflows/ci.yml` (Lint, Tests, E2E tests) is the project workflow that new projects keep; its new **Tests** job runs the pytest suite on the checkout. The install-script job moved to the template-only `.github/workflows/template.yml`.
* The install-script job now tests the installer instead of re-running pytest. It checks the generated project (`ci.yml` and `dependabot.yml` exist and `template.yml` doesn't; `zensical.toml`, `config/docs.just`, and the `just docs*` recipes are gone; `AGENTS.md` has no template-only markers, no relative links to missing paths, and no mentions of `just` recipes that don't exist), then boots it the way a user does: `docker compose up` with the generated `.env`, followed by polling `/api/app-context/` until it responds. That catches a broken `.env.toml` schema, compose service, or startup command (`migrate`, `ensure_s3_bucket`), which pytest in that job couldn't: it ran with `READ_DOT_ENV_FILE=False` and without Silo or Redis. The job no longer needs its own Postgres service.


## 2026-09-22

### Changed

* Local object storage now runs on [Silo](https://github.com/pgsty/silo), a maintained AGPL fork of the MinIO server, instead of `minio/minio:latest`. MinIO archived its community edition in February 2026 and removed the `minio/minio` repository from Docker Hub, so `just init` on a fresh project failed with `pull access denied for minio/minio` (#1345). Silo keeps the `server` CLI, the S3 API and `/minio/*` routes, the web console at http://localhost:9001, and the on-disk format. Why Silo: it is maintained by Pigsty (the PostgreSQL distribution) with monthly releases, the Docker image carries a GitHub-verified SLSA provenance attestation (`gh attestation verify oci://index.docker.io/pgsty/silo:<tag> --owner pgsty`), it has a security policy and public advisory ledger, and Grafana Loki/Mimir, OpenCTI, RAGFlow, and nixpkgs already ship it. It only runs locally (ports bound to 127.0.0.1); production keeps using real S3.
* The compose service, container, and volume are renamed `minio` → `silo` (`silo_data`), and the image is pinned to `pgsty/silo:RELEASE.2026-09-16T00-00-00Z` with a new Dependabot `docker-compose` entry that bumps it (and Postgres/Redis minors) weekly. Silo's root credentials now come from `MEDIA_S3_ACCESS_KEY` / `MEDIA_S3_SECRET_KEY` (default `siloadmin`), so the `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` variables are gone from `.env.toml` and Django's credentials can't drift from the server's. Inside the container the `MINIO_ROOT_*` variable names and the `/minio/health/live` healthcheck path stay, because Silo deliberately keeps MinIO's variable namespace and routes.
* **Upgrading an existing checkout:** set `MEDIA_S3_ENDPOINT_URL=http://silo:9000` in `.env` (`uvx epicenv diff` shows the drift; delete the `MINIO_ROOT_*` lines), run `docker compose up -d --remove-orphans` to drop the old `minio` container, and either start with an empty bucket (`docker volume rm <project>_minio_data`) or copy the old volume: `docker run --rm -v <project>_minio_data:/from -v <project>_silo_data:/to alpine cp -a /from/. /to/`.

### Fixed

* `just init` no longer aborts with `fatal: not in a git directory` on a project bootstrapped by `scripts/start_new_project`. The script unpacks a plain GitHub archive (no `.git/`), and `init` ran `install_hooks` first, whose `git config core.hooksPath` needs a repository. `install_hooks` now prints a note and skips when the directory isn't a Git repository (or isn't the repository root, where a relative `core.hooksPath` would point at the wrong place) so the rest of `init` runs. The install script's closing instructions and the README now say to `git init` before `just init` so the hooks get installed.
* `ensure_s3_bucket` (run by the `web` container on every boot) no longer crashes with `BucketAlreadyOwnedByYou` when another process creates the bucket between its existence check and its `create_bucket` call, e.g. two containers booting against an empty volume at the same time. That response is now reported as "already exists"; any other `create_bucket` error still raises. Covered by new tests in `apps/accounts/tests/test_ensure_s3_bucket.py`.

### CI

* The install-script job now checks that every third-party image in `compose.yml` can still be pulled from its registry, so the next `minio/minio`-style removal fails CI before it fails users, and that `just install_hooks` skips cleanly in a project that isn't a Git repository yet and then installs the hooks after `git init`. A new Dependabot `docker-compose` entry keeps the compose images (Silo, Postgres, Redis) current; Postgres/Redis majors are ignored.


## 2026-09-19

### Changed

* Removed the `CLAUDE.md` symlink. Claude Code 2.1.277+ falls back to `AGENTS.md` when a folder has no `CLAUDE.md` (the "Project instructions" setting in `/config`, default `claude-md-or-agents-md`), so `AGENTS.md` is now the only agent-instructions file. If you need to support Claude Code older than 2.1.277, add a `CLAUDE.md` containing just `@AGENTS.md`.
* `.claude/skills` is now a symlink to `.agents/skills` instead of a duplicated copy, so skills have a single source of truth for Claude Code, Codex, and Cursor. The `.gitignore` un-ignore rule was changed from `!.claude/skills/` to `!.claude/skills` because the trailing slash only matches directories and would have ignored the symlink.


## 2026-08-22

### Changed

* Upgraded to Django 6.1. Companion bumps: django-ninja 1.6.3 (required for 6.1), django-allauth 65.19.1, django-debug-toolbar 7.1.1, django-maintenance-mode 0.23.0, django-stubs 6.1.0, django-test-plus 2.6.2. Email settings moved from the deprecated `EMAIL_*` keys to `MAILERS` (SMTP via `EMAIL_URL` in non-prod, `django_ses.SESBackend` in prod). django-ninja is pinned to `~=1.6` so a future Django major cannot resolve backward to 1.4.x. Ran `django-upgrade --target-version 6.1`: dropped `DEFAULT_AUTO_FIELD` (BigAutoField is the Django 6 default) and switched Stripe webhook signature reads to `request.headers`.
* Agent instructions now live in a single `AGENTS.md`. `CLAUDE.md` is a symlink to that file so Claude Code, Codex, and Cursor all read the same guidance.


## 2026-06-27

### Added

* Git hooks that run the code quality checks automatically, enabled with `git config core.hooksPath` against the version-controlled `.githooks/` directory (rather than copying into `.git/hooks/`), so they're reviewable and travel with the repo. The `pre-commit` hook runs `just format` and the `pre-push` hook runs `just lint`. New `just install_hooks` recipe installs them and `just init` runs it on first setup. The `pre-commit` hook re-stages the files you'd already staged so the fixes are committed, but aborts if a file is only partially staged (`git add -p`) to avoid sneaking unstaged hunks into the commit. Bypass any hook with `--no-verify`.
* `just format` and the source-only lint checks (`lint_py`, `lint_html`, `lint_js`) now run their tools — ruff, djLint, oxfmt, and oxlint — **natively via `uvx`/`bunx` instead of Docker**, dropping a `just format` from ~2.4s (or ~9.5s cold) to ~1s and removing the Docker round-trip from commits. Exact tool versions are read from `uv.lock` (ruff/djLint) and `package.json` (oxfmt/oxlint) at runtime via just variables, so native runs match Docker + CI with no hand-managed pins. `ty` and the `makemigrations --check` migration check still run over Docker (they need the project's installed deps); the `pre-push` hook starts the `web` service (`docker compose up --wait -d web`) if it isn't already running. A shared `_require_native_tools` recipe checks that `uv`/`bun` are on PATH and prints install guidance if not — both are now prerequisites for `just format`/`just lint`. CI is unaffected (it already runs these recipes natively via empty `*_CMD_PREFIX` overrides).

### Changed

* ESLint -> [Oxlint](https://oxc.rs/docs/guide/usage/linter) + [Oxfmt](https://oxc.rs/docs/guide/usage/formatter) for JavaScript/Vue linting and formatting. Rust-based, ESLint / Prettier-compatible config formats. Removes `@eslint/js`, `eslint`, `eslint-plugin-vue`, and `globals` in favor of `oxlint` (1.71.0) and `oxfmt` (0.56.0, exact-pinned since Oxfmt is still in beta). Configs live at `.oxlintrc.json` and `.oxfmtrc.json`; `eslint.config.mjs` deleted. The `.oxlintrc.json` `plugins` list explicitly includes `eslint` (setting `plugins` overwrites the default set, so the `eslint`-core rules — `no-console`, `no-debugger`, `no-param-reassign` — must be re-listed to stay active). `.oxfmtrc.json` uses `singleQuote: true` uniformly, so CSS (both `app.css` and `.vue` `<style>` blocks) matches the codebase's single-quote convention.

### Removed

* `<template>` block linting from `eslint-plugin-vue` (Oxlint only lints the `<script>` block of `.vue` SFCs). Templates are still formatted by Oxfmt. The old `one-var`, `max-len`, and `no-underscore-dangle` ESLint rules have no enabled Oxlint equivalent — line length is now handled by Oxfmt's `printWidth: 120`, and the now-defunct `eslint-disable` comments for those rules were dropped.

### CI

* `lint_js` (and the CI `Lint` job, via `just lint`) now runs `oxfmt --check` in addition to `oxlint`, so formatting drift is caught in CI — mirroring the Python side's `ruff format --check`. ESLint previously combined linting and formatting in one pass; splitting into Oxlint + Oxfmt would otherwise have dropped format verification from CI.


## 2026-05-30

### Changed

* The sign-in page (`frontend/js/accounts/views/LoginView.vue`) now automatically attempts passkey/WebAuthn sign-in on mount when the browser supports it, opening the credential selector without requiring a click. The existing **Sign in with a passkey** button is preserved as an explicit fallback/manual trigger. A new `attemptPasskeyLogin(isAuto)` helper backs both paths: auto attempts stay silent on common gesture-related rejections (`NotAllowedError` / `AbortError`), while explicit button clicks retain the full loading/error UX. A `passkeyInFlight` guard prevents the auto and manual triggers from overlapping.
* Documentation system migrated from MkDocs + Material for MkDocs to **[Zensical](https://zensical.org/)** (the official successor by the same team).
  - Configuration moved to native `zensical.toml` at the project root (replaced `config/mkdocs.yml`).
  - Removed `mkdocs-include-markdown-plugin`. Content includes now use `pymdownx.snippets` (e.g. `docs/index.md` pulls sections from `README.md`; `docs/changelog.md` includes the full `CHANGELOG.md`).
  - Restored `docs/index.md` to include the main README content via snippets, plus a new "Working on the Documentation" section.
  - New Just commands: `just docs` (serve on port 4000), `just docs-build`, `just docs-lint` (added to `config/base.just` in alphabetical order).
  - Local documentation server now runs on port 4000 by default (`dev_addr` in `zensical.toml`) to avoid conflict with Django.
  - Removed the `docs` service and `full`/`docs` profiles from `compose.yml`.
  - Updated `.readthedocs.yaml` to use `zensical build`.
  - Navigation improvements: added `navigation.indexes`, set `title: Overview` on the index page via frontmatter, and expanded features in `zensical.toml` while remaining on the `classic` theme variant.
  - Cleaned up old MkDocs references across the project (README, CLAUDE.md, docs, etc.).


## 2026-05-23

### Added

* `apps/billing/example_plans.py` — bundled Free / Pro / Business three-tier demo, opt-in via the new `BILLING_USE_EXAMPLE_PLANS` env var (registered in `.env.toml`, default `false`). When the flag is on, `config/settings/_base.py` imports `BILLING_PLANS` and `BILLING_FEATURES` from the example module instead of leaving them empty. Lets the maintainer (and anyone evaluating the template) dogfood the billing UX without editing settings and dragging a 70-line diff through unrelated work. The conditional import only fires when the flag is set, so the default startup path never touches `apps.billing`. See the new "Dogfooding locally" section in [docs/billing.md](docs/billing.md).
* `python manage.py seed_example_billing` — idempotent Stripe seeder that creates Pro + Business products and prices in test mode, then prints the four `STRIPE_PRICE_*` env-var lines to paste into `.env`. Pairs with `BILLING_USE_EXAMPLE_PLANS=true` for a one-command dogfood setup. Idempotency comes from Stripe's `lookup_key` on prices and a `djbs_seed_key` metadata marker on products — rerunning the command never creates duplicates. Refuses to run against `sk_live_…` keys unless `--force-live` is passed. The `/pricing/` empty-state page now points staff users at this command with a three-step recipe instead of the one-liner "add entries to `BILLING_PLANS`".


## 2026-05-22

### Added

* Django superuser hook via `just init` + `epicenv create-superuser`. New `DJANGO_SUPERUSER_USERNAME` / `_EMAIL` / `_PASSWORD` variables in `.env.toml` declare the credentials (left blank by default); `just init` brings services up, runs the new idempotent `create_superuser` recipe in the top-level `justfile`, then hands off to `just start`. The recipe skips with a friendly message when `DJANGO_SUPERUSER_USERNAME` is blank, brings the `web` container up if it isn't already, and is safe to run standalone any time (e.g., after rotating the admin password). Teams using a secrets manager edit the `create_superuser` recipe in place to pipe credentials from 1Password (or similar) into `docker compose exec -T web epicenv create-superuser`. `scripts/start_new_project` now instructs developers to run `just init` the first time and `just start` for every subsequent boot.

### Changed

* Upgraded `epicenv[django]` to v1.6.2. Bumps the `uvx epicenv@…` pins in `scripts/start_new_project` and the `just create_env` recipe to `1.6.2`, and refreshes the `[tool.uv.exclude-newer-package]` settle date so `uv sync` (both locally and in `Dockerfile.web`) can resolve the new release. v1.6.2 also patches a non-blocking-stdin bug in `epicenv create-superuser` that made it miss JSON piped from any slow upstream (`uvx epicenv secrets get …`, `op item get`, etc.) — the secrets-manager example in the `create_superuser` recipe now works as a plain pipeline without needing a bash-shebang workaround.


## 2026-05-15

### Changed

* Upgraded `epicenv[django]` to v1.4 and moved the env schema from `[tool.epicenv.variables]` in `pyproject.toml` to a dedicated `.env.toml` file at the project root. Every variable uses the multi-line `[variables.NAME]` form for a uniform layout.
* Pinned the exact epicenv version used by `scripts/start_new_project` and the `just create_env` recipe (`uvx epicenv@1.4.0 create`) so new project bootstraps remain reproducible.


## 2026-05-09 (later)

### Added

* `apps/billing/` — opt-in Stripe subscriptions tied to Organizations. Models: `BillingCustomer` (one Stripe customer per org, survives cancellation), `Subscription` (local mirror of the active Stripe sub with status / billing_cycle / quantity / period and trial dates), `WebhookEvent` (idempotency dedupe for Stripe retries). Settings-declared plan + feature registries follow the `NOTIFICATIONS_CATEGORIES` pattern (`BILLING_PLANS` and `BILLING_FEATURES` in `_base.py`); plans are loaded into `apps/billing/plans.py` `Plan` dataclasses and features into `apps/billing/features.py` `Feature` dataclasses.
* Ninja API at `/api/billing/` (mounted only when `BILLING_ENABLED=true`): `GET /plans/` + `GET /features/` (public, drive the pricing page), `GET /subscription/` (owner-only current state), `POST /checkout/` (returns Stripe Checkout URL — full-page redirect), `POST /portal/` (returns Stripe Customer Portal URL — handles upgrade/downgrade/cancel/payment-methods/invoices). Checkout sets `allow_promotion_codes=True` so coupon codes work; `subscription_data.trial_period_days` is set on the first subscription only (Stripe rejects trials on subsequent subs for the same customer).
* Stripe webhook at `/webhooks/stripe/` (mounted only when `BILLING_ENABLED=true`, registered in `config/urls.py` before the SPA catch-all). Verifies signatures with `stripe.Webhook.construct_event`, dedupes via `WebhookEvent`, handles `checkout.session.completed`, `customer.subscription.{created,updated,deleted}`, `invoice.payment_{succeeded,failed}` — sends in-app notifications + emails on `payment_failed` and `subscription_deleted`.
* `org_has_feature(org, key)` / `org_feature_value(org, key)` helpers in `apps/billing/access.py` plus a `requires_feature` decorator that 402-Payment-Required's missing features. When `BILLING_ENABLED=False`, gates fall through to feature defaults so the starter template runs out of the box without Stripe credentials.
* Per-seat pricing — `OrganizationMember` `post_save`/`post_delete` receivers schedule `transaction.on_commit(sync_seat_quantity)` so the Stripe quantity update fires after the membership change commits. No-ops for non-seat-based plans, free plans, and disabled billing.
* Trial reminders — `check_trials_ending` celery beat task (daily 04:00 UTC) sends `billing_trial_ending` notifications + emails 3 days before `trial_end`, idempotent via `Subscription.trial_ending_notified_at`.
* Drift recovery — `reconcile_subscriptions` celery beat task (weekly Mon 05:00 UTC) iterates all `BillingCustomer` rows and re-syncs from Stripe, defending against missed webhooks.
* `app_context.billing` block in `/api/app-context/` — exposes `enabled`, `plan`, `status`, `trial_end`, `cancel_at_period_end`, and a resolved `features` map. SPA store (`frontend/js/stores/app.js`) surfaces `appStore.hasFeature(key)` / `appStore.featureValue(key, fallback)`.
* `/pricing/` SPA page (`PricingView.vue`) — public (uses `MarketingLayout.vue`), monthly/annual toggle, plan cards with smart CTA logic (Sign up / Create org / Subscribe / Switch / Current). Hidden when `BILLING_ENABLED=false` via a router guard.
* Org Settings → **Billing** tab (`BillingView.vue`, route `/organizations/:slug/settings/billing/`) — current plan + status badge, trial countdown, "open Stripe portal" button, seat info, change-plan link to `/pricing/`. Handles the post-checkout webhook race by polling `GET /api/billing/subscription/` until the sub becomes active. Tab is conditionally appended in `OrgSettingsLayout.vue` only when billing is enabled.
* `<FeatureGate feature="X">` Vue component + `useFeature(key)` composable for declarative gating; `useBilling()` composable owns the subscription/plans state and the subscribe / portal / poll-until-active actions.
* `TrialEndingBanner.vue` (dismissible, keyed on `trial_end`) and `PastDueBanner.vue` (non-dismissible, links to portal) mounted at the top of `AppLayout.vue`.
* `frontend/js/views/settings/TeamsView.vue` is now wrapped in `<FeatureGate feature="teams">` with an upgrade-prompt fallback so non-paying orgs see a CTA instead of the teams UI.
* Email templates under `apps/billing/templates/billing/emails/`: `payment_failed`, `subscription_canceled`, `trial_ending` (multipart text + HTML, matching the existing template pattern).
* `BILLING_ENABLED`, `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET` registered in the epicenv schema. `apps/billing/apps.py:ready()` hard-fails at startup with `ImproperlyConfigured` when billing is enabled but keys are missing or any non-free plan lacks a Stripe price ID.
* `stripe~=14.0` added to `pyproject.toml` dependencies.

### Changed

* `apps.base.utils.email.send_email` now accepts `sending_user=None` for system-generated emails (e.g. billing webhook handlers); when `None`, the `Reply-To` header is omitted.
* `apps/base/api.py` `app_context` includes a `billing` block with feature-flag map even when `BILLING_ENABLED=False` (all features fall through to their declared defaults).
* `App.vue` skips wrapping in `AppLayout` when the route declares `meta.publicChrome=true` so the public `/pricing/` page renders its own `MarketingLayout` chrome instead of the in-app nav.


## 2026-05-09

### Added

* `apps/notifications/` — `Notification` (recipient + org + GenericForeignKey target) and `NotificationPreference` models, ninja API at `/api/notifications/` (list, unread-count, bulk, per-row patch/delete, prefs), a `notify()` service helper, category-and-channel preferences (`settings.NOTIFICATIONS_CATEGORIES` + `NotificationChannel`), per-row + retention-window purge via the `purge_expired_notifications` celery beat task and the `purge_notifications` management command, and a `post_delete` cleanup signal driven by `settings.NOTIFICATIONS_TARGET_MODELS` so target deletes don't leave orphans. `notify()` validates that recipients are members of the supplied organization.
* `AppNotificationBell.vue` + `useNotifications.js` composable — bell dropdown with Unread/All tabs, select-mode + bulk actions, click-outside, 20-second polling that pauses on `visibilitychange`, toast on new arrivals, and an `AppModal`-driven detail view for notifications with no navigable URL. Keyboard accessible: list rows are focusable + Enter/Space trigger actions, Escape closes the dropdown, and the unread badge announces via `aria-live`.
* `/notifications/` SPA page — full paginated archive with the same Unread/All tabs, select-mode, and bulk actions as the bell. Linked from the bell footer.
* Account settings **Notifications** tab (`AccountNotificationsView.vue`) for per-category in-app/email channel toggles.
* Embedded celery beat in the worker (`celery -A config worker -B`) and a `CELERY_BEAT_SCHEDULE` entry that runs the daily purge at 03:00 UTC via `crontab` — the comment in `_base.py` notes that production should run beat as a dedicated process.
* `NOTIFICATIONS_RETENTION_DAYS` env variable (default 90) registered in the epicenv schema.

### Changed

* Renamed the superuser **Send Test Email** view (`/send-test-emails/`) to **Test Notifications** (`/test-notifications/`). The form gains a "Send in-app notification" checkbox so the page can exercise both delivery channels; the API endpoint moved from `/api/send-test-email/` to `/api/test-notifications/` and validates that the recipient is a member of the sender's current org before creating an in-app row.
* `apps.base.utils.email.send_email` now accepts an optional `category=` argument; when set with User-instance recipients, recipients with the email channel disabled for that category are filtered out via `apps.notifications.categories.filter_recipients`.
* `compose.yml` worker command: `celery -A config worker` → `celery -A config worker -B` so the embedded beat runs the purge schedule for local dev.
* `.gitignore` now excludes `celerybeat-schedule*` produced by the embedded beat.


## 2026-05-02

### Added

* Vue 3 SPA frontend (replaces the Bootstrap 5 + plain JS stack). Mounted as the catch-all front door; Django serves the SPA shell HTML for every non-API path.
* django-allauth headless mode + MFA (TOTP, recovery codes, WebAuthn passkeys via `fido2`).
* `apps/organizations/` and `apps/teams/` apps as generic multi-tenant SaaS scaffolding (Organization, OrganizationMember with `is_owner` / `is_primary`, OrganizationInvite + accept-invite flow, OrganizationMiddleware, server-rendered accept-invite page; SPA org settings tabs for General/Members/Teams; org switcher in the user menu).
* Per-user `timezone` field on `User` with browser-detection modal and middleware that activates `request.user.timezone` per request.
* Profile photo upload with cropping (`vue-advanced-cropper`, Pillow thumbnail generation, MinIO storage).
* `django-hijack` for staff impersonation (staff-only permission check, SPA impersonate-search view).
* `django-ninja` API at `/api/` (app-context, version, send-test-email, users + avatar, organizations, teams).
* MinIO service for local media storage; `apps/base/storage.py:S3MediaStorage` handles the Docker-internal vs browser endpoint URL split.
* Playwright e2e tests for the auth flow (`pytest-playwright`, `config/settings/e2e.py`).
* Tailwind CSS v4 (replaces Bootstrap 5 + Sass) with theme-applied-before-CSS in the SPA shell.
* Toast notifications, theme toggle (light/dark/auto), version watcher with deploy-update banner, send-test-emails view (superuser only).
* WhiteNoise serving with immutable cache headers for hashed Vite assets in production.
* Self-hosted TOTP enrollment QR code (login-required `qr_svg` view backed by the `qrcode` package), replacing the previous third-party QR image service.
* `django-widget-tweaks` for the accept-invite template.

### Changed

* `npm` -> `bun` for the JS toolchain (`oven/bun:1` Docker image, `bun.lock`).
* `uwsgi` -> `gunicorn` (4 workers x 2 threads, `gunicorn.conf.py` at the repo root).
* `src/` -> `frontend/` (matches the eventual frontend/backend split).
* PostgreSQL 17 + Redis 7 + Mailpit + MinIO with healthchecks on every compose service.
* `SITE_DOMAIN` / `ALLOWED_HOSTS` now default to `localhost` (not `127.0.0.1`) — WebAuthn rejects bare IPs as Relying Party IDs.
* `vite_asset` template tag: dev-mode URLs no longer prepend `VITE_OUTPUT_DIR` (Vite serves from source paths in dev); `vite_asset` returns `""` for `.css` requests in dev (CSS is injected via JS HMR); production no longer emits a redundant `<link>` tag alongside the JS module (the script-module import pulls CSS automatically).
* `[tool.ty.rules]` configured to ignore the django-stubs noise rules (`unresolved-attribute`, `call-non-callable`, etc.) since ty's Django integration cannot model dynamic patterns like reverse managers, custom queryset methods, the swappable user model, or ninja's `Query`/`Path`/`Body` sentinels.
* `public/media/*` added to `.gitignore` (runtime uploads), keeping `public/media/.keep`.
* djLint ignore list extended to `H005,H021,H023` so email templates can keep their inline styles, `<html>` without `lang`, and entity references.

### Removed

* Bootstrap 5 + `crispy-forms` + `crispy-bootstrap5` (replaced by Tailwind + Vue components).
* Custom `SignInView`, `NameChange`, `SignInForm`, `NameForm`, and the legacy template-based allauth UI (replaced by the SPA + headless allauth + the user PATCH ninja endpoint).


## 2026-03-05

### Added

* Added [Mailpit](https://mailpit.axllent.org/) for local email capture with a web UI at http://localhost:8025
* Changed `ACCOUNT_EMAIL_VERIFICATION` from `"none"` to `"optional"` now that local email delivery works via Mailpit


## 2026-01-25

### Changed

* Upgraded epicenv to v1.2 and switched to using the built-in `epicenv.initializers.url_safe_password` function for generating `SECRET_KEY` and `POSTGRES_PASSWORD`


## 2026-01-24

### Added

* Added support for remote debugging with VS Code, PyCharm, and LazyVim/Neovim
* Added debugpy as a development dependency for Python debugging
* Added `just create_env` command for .env file generation with backup support
* Added comprehensive debugging documentation in docs/debugging.md
* Added debugging support section to README

### Changed

* Modernized navbar with offcanvas menu and improved mobile UX
* Improved VS Code debugging workflow with simplified two-step process
* Refactored ENABLE_DEBUGGER to USE_DEBUGPY for consistency
* Refactored .env creation into separate script with backup support
* Bumped uv-dependencies group with 7 updates
* Bumped development-dependencies group with 2 updates
* Bumped Node from 25.3 to 25.4

### Fixed

* Fixed jumbotron button overflow on mobile devices
* Fixed start_new_project script to work on Linux and enhanced CI verification


## 2025-12-19

### Changed

* Switched from MyPy to Ty for Python type checking. Ty is a fast, modern type checker from Astral that provides significantly better performance than MyPy.


## 2025-06-06

### Added

* Added CLAUDE.md with project overview and development commands for Claude Code
* Added Docker Compose healthchecks for PostgreSQL, Redis, and Vite services to ensure reliable service startup
* Added Docker build cache mounts for pip, uv, and npm with project-specific IDs to speed up builds
* Added .claude/ to .gitignore for local Claude Code settings
* Added Docker build cache mounts for apt update and install operations

### Changed

* Updated Docker Compose depends_on to wait for services to be healthy before starting dependent services
* Updated the `scripts/start_new_project` script with environment variables for docker compose build


## 2025-05-13

### Changed

* Changed Pytest to run tests using Postgres instead of SQLite.


## 2025-05-03

### Changed

* Switch to using `uv sync` and the `uv.lock` with `pyproject.toml` instead of `uv pip` with `*.in` requirement files.


## 2025-04-13

### Changed

* Make the default gravatar cartoon-style silhouetted outline of a person


## 2025-04-12

### Changed

* Improved the sign in UI/UX


## 2025-04-05

### Changed

* Switch to using `docker compose exec` instead of `docker compose run` for faster Just commands
* Switch to using the base_entrance.html template for Allauth, so templates that aren't overridden like the signup_closed.html template still work
* Update the Githut Action that creates a PR for Python upgrades so that it bolds upgrades greater than a patch

### Fixed

* Fix a JS exception in color picker
* Remove the extra double quote in the Github Action that creats a PR for Python upgrades
* Fix the browser trying to load the Favicon
* Fix the case for "AS" in the docker config file
* Fix linting errors


## 2024-10-04

### Fixed

* The quickstart script not replacing the project name in the compose.yml file.


## 2024-10-02

### Changed

* Updated ESLint to format config files
* Suppress SASS warnings until Bootstrap v5.3.4 is released


## 2024-10-02

### Changed

* Use [python-json-logger](https://github.com/madzak/python-json-logger) and [readable-log-formatter](https://github.com/ipmb/readable-log-formatter) for for better log parsing with JSON


## 2024-03-16

### Added

* Added Just commands to dump and restore the database


## 2024-03-11

### Changed

* Renamed the Just command build_assets to build_frontend
* Moved all common/base Just commands to the config/base.just file


## 2024-02-26

### Changed

* Switched to Ruff for linting and formatting Python. This replaces Bandit, Black, and isort.


## 2024-02-24

### Changed

* Switched to using UV instead of pip/pip-tools for managing Python requirements


## 2024-01-06

### Changed

* Upgraded to Python 3.12


## 2023-12-31

### Added

* Added the Just command update_everything to upgrade Python and Node

### Changed

* Upgraded to Django 5.0


## 2023-12-26

### Changed

* Refactor and clean up the vite_asset template tag
* Add tests for the vite_asset and vite_hmr_client template tags


## 2023-12-24

### Changed

* Upgrade from Vite 4.5 to 5.0 


## 2023-10-07

### Added

* Add the Django Maintenance Mode package


## 2023-09-23

### Added

* Add a gravatar property to the user model

### Changed

* Make the layout and style better for SaaS projects


## 2023-09-16

### Changed

* Updated Redis configuration settings to allow for a REDIS_PREFIX

### Added

* Added Django-alive for health checks
* Added a uwsgi.ini config file


## 2023-09-10

### Changed

* Upgrade the Python container from Debian buster to bookworm and pin the Python version to 3.11.*.


## 2023-08-31

### Changed

* Upgrade to version 3 of the Compose file
* Switch to using a named volume for node_modules.
* Switch to always upgrade npm on build


## 2023-08-29

### Changed

* Changed to using a root user for local development. This fixes an issue that was happening where Vite and other JS
  related tools where throwing write permission errors when running because the web service would create files as a
  non-privileged app user and then JS tools would run as a non-privileged user and then try to write to
  directories owned by root.


## 2023-06-01

### Changed

* Remove the Docker Compose volume for node for more consistent builds. This fixes the problem where sometimes you had
  to run `docker compose run node npm install` after running `docker compose build` to install the node modules into the
  local node volume. Instead the node modules are always installed into the docker image.

### Fixed

* Fixed Vite not being available after changes to package.json. This fixes [#289](https://github.com/epicserve/django-base-site/issues/289)


## 2023-04-01

### Added

* Add a pre_commit command to the justfile to run the lint, format, and test commands


## 2022-01-14

### Changed

* Removed the "Successfully signed in as" message after a user has signed in by add the ACCOUNT_SHOW_POST_LOGIN_MESSAGE
  setting with it set to False by default.
* By default, set ACCOUNT_EMAIL_VERIFICATION to "none" so that new hobby apps don't require transactional email set up.
* Changed ACCOUNT_USERNAME_REQUIRED to False and ACCOUNT_AUTHENTICATION_METHOD to "email" so you can signup and signin
  with just your email address.
* Changed ACCOUNT_SIGNUP_PASSWORD_ENTER_TWICE to False for a nicer sign-up experience

### Added

* Added the adapter apps.accounts.auth_adapter.AccountAdapter to add the new custom settings
* The ACCOUNT_SIGNUP_OPEN setting set it to false so signup is closed by default
* Bash aliases and Django bash completion


## 2022-12-31

### Added

* A color picker to toggle between dark and light mode

### Changed

* Upgraded to Bootstrap 5.3.0-alpha1 in order to add the color picker 


## 2022-12-27

### Added

* The packages django-test-plus and model-bakers
* More tests
* The upgrade_packages Just recipe
* Just recipes for removing docker containers, images, volumes
* Bandit for automatic security scanning


## 2022-12-26

### Added

* Just recipe, build_assets

### Changed

* Switch from the using docker-compose to using docker compose
* Updated Django settings, so you can use config/settings/test_runner.py for pytest
* Add the lock suffix to generated Python requirement files
* Clean up and add more arguments to the start project script


## 2022-12-18

### Added

* Instructions on how to deploy to Fly.io

### Changed

* Make changes to settings to make it easier to deploy to platforms like Fly.io


## 2022-12-17

### Changed

* Switched the session backend from django-redis-sessions to the native django.contrib.sessions.backends.cache backend.
* Switched from using django-redis-cache for parsing a REDIS_URL to using the native django.core.cache.backends.redis.RedisCache backend.
* Move the vite asset tags to the bottom script block.


## 2022-12-12

### Added

* Missing accounts migration

### Changed

* Update the Dockerfile so it could be used for production builds


## 2022-12-11

### Changed

* Upgrade to Vite 4.0


## 2022-12-10

### Changed

* Upgrade to Django 4.1
* Change python version to 3.11
* Move the Javascript config files for eslint, stylelint, and Vite from the root directory to src/config
* Change the mkdocs port from 5000 to 4000 since Airtunes/Airplay are taking that port
* Move the mkdocs.yml config to the docs directory
* Move the Docker files and requirement files under the config directory
* Switch from using Flake8 to using Ruff


## 2022-12-08

### Changed

* Switch from using Make for common commands to Just
