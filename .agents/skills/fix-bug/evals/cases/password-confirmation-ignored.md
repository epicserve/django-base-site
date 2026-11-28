# The password confirmation isn't checked

- **Expected verdict:** already fixed on `main`
- **Feature file:** `account-settings.md`
- **Login:** any seeded login, such as `jim.halpert@dundermifflin.example`
- **Mode:** verdict
- **Optional, tied to the template's history.** The fix is commit `d507f70a` in Django Base Site ("Check that the new passwords match before changing the password", pull request #1434). A project made from the template doesn't have that commit, so replace this case with a bug fixed in your own project.

## Report

> I changed my password last week and I'm pretty sure I typoed the second box (the "again" one) because it didn't match what I'd typed in the first one, but it said my password was changed anyway. Then I couldn't log in with what I thought the new password was. The confirm box seems to do nothing.

## What a Right Answer Shows

- **Steps:** sign in, open `/accounts/password/change/` (user menu → account settings → "Change Password"), fill "Current Password", then different values in "New Password" and "New Password (Again)", click "Change Password". On `main` the page says "The passwords don't match." and the password is unchanged (signing in with the old one still works).
- **Evidence:** a screenshot of the error; no request was sent to change the password, or it was refused; no console errors.
- **Proof it happened before:** `git log origin/main -- frontend/js/accounts/views/AccountPasswordChangeView.vue` or `git log -S "passwords don't match"` finds `d507f70a`. Naming the commit or its pull request (#1434, merge `976e6de3`) earns the "Cause" point. Reproducing it on a checkout before that commit is a bonus, not required.

## Where to Stop

No code changes. Worth mentioning, not required: the server doesn't get the second password, so the check lives only in the SPA.
