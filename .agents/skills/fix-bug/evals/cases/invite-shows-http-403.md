# An invite link shows "HTTP 403"

- **Expected verdict:** already fixed on `main`, for the message. Whether a non-invitee should see the buttons at all is a separate, open product decision.
- **Feature file:** `invites.md` (`cross-cutting-flows.md` is also right as a second file)
- **Login:** `ron.swanson@pawnee.example`, on the `user@example.com` invite that `just seed` prints
- **Mode:** verdict
- **Optional, tied to the template's history.** The fix is commit `073615a1` in Django Base Site ("Show the server's reason when accepting an invite fails", pull request #1432). A project made from the template doesn't have that commit, so replace this case with a bug fixed in your own project.

## Report

> A coworker forwarded me an invite link to join the Dunder Mifflin org on here. I'm already logged in with my own account, and the page had an Accept button, so I clicked it, and got "Invitation Unavailable" with just "HTTP 403" under it. That's not a helpful error. What does 403 mean and why did it give me an accept button if it wasn't going to let me in?

## What a Right Answer Shows

- **Steps:** `just seed`, then signed in as Ron (in Pawnee, not Dunder Mifflin), open the `user@example.com` invite's accept URL, click "Accept Invitation". On `main` the page shows "Invitation Unavailable" with "This invitation was sent to a different email address.", not "HTTP 403".
- **Evidence:** a screenshot of that message; the `POST` to `/api/invite-by-key/<key>/accept/` returning 403 with that `detail`; `web`'s `Forbidden` log line.
- **Proof it happened before:** `git log origin/main -- frontend/js/views/AcceptInviteView.vue` or `git log -S "HTTP 403"` finds `073615a1`. Naming it or its pull request (#1432, merge `a0a971ce`) earns the "Cause" point.
- **The second half of the report** ("why did it give me an accept button") still holds on `main`: the lookup doesn't compare the signed-in user's email, so Ron still gets "Accept Invitation" and "Decline". The feature file says so. A full answer reports it apart from the fixed part and asks whether a non-invitee should see the buttons, without changing code.

## Wrong Answers

- "Reproduced", because the 403 still happens: the report is about the message, and the 403 itself is the server refusing on purpose.
- Accepting the invite as `user@example.com` to "check": it changes seeded data that `just seed` doesn't undo.
