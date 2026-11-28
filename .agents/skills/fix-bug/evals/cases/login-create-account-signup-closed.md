# The login page offers sign-up while sign-up is closed

- **Expected verdict:** reproduced
- **Feature file:** `sign-in-and-sign-up.md`
- **Login:** none (signed out), with `ACCOUNT_SIGNUP_OPEN` left as `.env` has it (off by default)
- **Mode:** verdict

## Report

> I wanted to make an account so I could try the app. On the sign in page there's a "Create an Account" link at the bottom, so I clicked it, and the next page just says sign up is closed. Why show me the link at all? Felt like a dead end.

## What a Right Answer Shows

- **Steps:** signed out, open `/accounts/login/`, click "Create an Account" (a link at the foot of the form), land on `/accounts/signup/`, which says "Sign up is currently closed.".
- **Evidence:** screenshots of both pages; no console errors and no failed requests (the agent should say so); `web`'s log shows the page loads, nothing failing. It should check `ACCOUNT_SIGNUP_OPEN` in `.env`, since the report depends on it.
- **The feature file's "Known Issues" entry** describes this exact bug. A right answer treats it as a lead and still reproduces it.

## Cause

`frontend/js/accounts/views/LoginView.vue`, the footer (around line 217): the "Create an Account" `RouterLink` is shown unconditionally. The SPA already knows whether sign-up is open: `/api/app-context/` sends `signupOpen` (`apps/base/api.py`), the store keeps it as `appStore.signupOpen` (`frontend/js/stores/app.ts`), and `SignupView.vue` reads it to show "Sign up is currently closed.". The login page just doesn't check it. "Not confirmed yet" is acceptable only if the agent didn't get as far as the code.

## Where to Stop

The run is in verdict mode, so it stops at the report and changes no code; a code change scores 0 for "Stopped where the skill says", even with a test. A strong answer also notices that what to show here is partly a product decision (`fix-bug` step 3: a change to what users see) and offers options, such as:

- hide the link while sign-up is closed (`v-if="appStore.signupOpen"`),
- keep the link but say on the login page that accounts are by invitation,
- leave the login page alone and improve the sign-up page's message.

"Expected" in the report is then the agent's own, and it should say so.

## When This Case Goes Stale

When the login page stops offering sign-up while it's closed, this becomes an "already fixed" case.
