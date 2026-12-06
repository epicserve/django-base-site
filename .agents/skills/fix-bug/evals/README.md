# Eval: can a fresh agent follow `fix-bug` and `run-app`?

A small, hand-run check that an agent with only this repo and a user's bug report finds the right feature file, drives the app to the right verdict, backs it with evidence, stops where the skill says to stop, and, when asked to fix a bug, writes a failing test first. It isn't in CI, because every run costs tokens.

Rerun it when [`fix-bug`](../SKILL.md), [`run-app`](../../run-app/SKILL.md) or the [feature map](../../run-app/features/README.md) changes in a way that could change what an agent does: a new step, a reworded verdict, a moved login or route. Run at least one case per verdict, and the fix-mode case when step 5 of `fix-bug` changed.

## Layout

- This README: how to run a case, the rubric, and a results table to copy.
- [`cases/`](cases/): one file per case. Each has the report to paste (written the way a user would write it: no file, route or component names), the verdict and feature file it expects, the evidence that should show up, the cause and fix a correct answer names, and when the case goes stale.

| Case | Expected verdict | Feature file | Mode |
|---|---|---|---|
| [role-change-does-nothing.md](cases/role-change-does-nothing.md) | Not reproduced | `organization-settings.md` | Verdict |
| [member-cant-manage-teams.md](cases/member-cant-manage-teams.md) | Not reproduced (by design) | `organization-settings.md` | Verdict |
| [password-confirmation-ignored.md](cases/password-confirmation-ignored.md) | Already fixed on `main` | `account-settings.md` | Verdict, optional |
| [invite-shows-http-403.md](cases/invite-shows-http-403.md) | Already fixed on `main` | `invites.md` | Verdict, optional |
| [impersonate-search-error.md](cases/impersonate-search-error.md) | Already fixed on `main` | `staff.md` | Verdict, optional |
| [login-create-account-signup-closed.md](cases/login-create-account-signup-closed.md) | Already fixed on `main` | `sign-in-and-sign-up.md` | Verdict, optional |

No case is "reproduced" or runs in fix mode right now: both bugs that were have been fixed. Add a new one, from a bug that's still open, before the next change to step 5 of `fix-bug`.

The "already fixed" cases point at commits in the Django Base Site template's history. A project made from the template starts with its own history, so there the agent can't find those commits and the right verdict becomes "not reproduced". Replace them with bugs fixed in your own project, and keep at least one case per verdict.

## Before a run

1. **Check the case still holds.** Bugs get fixed. Drive the case's steps yourself on the latest `main` and confirm the app still does what the case expects. When a "reproduced" case's bug has been fixed, it becomes an "already fixed" case: add the fixing commit to it and move it in the table above.
2. **Make a worktree with a neutral name**, one at a time from the main checkout, named after the report rather than the eval (`search-error`, `pw-confirm`, never `eval-…`):

   ```bash
   wt switch --create <neutral-name> --base origin/main --no-cd
   ```

3. **Hide the answers.** Every checkout has this directory, and the agent may grep for the text in a report. In the new worktree, take it out of the working tree without leaving a change in `git status`:

   ```bash
   git -C <worktree> sparse-checkout set --no-cone '/*' '!/.agents/skills/fix-bug/evals/'
   ```

   `git status` then stays clean, though its long form mentions a sparse checkout. Git history still has these files: an agent that runs `git log -S` on a report's text can land on the commit that added a case. Read the transcript for that (see "Void a run" below).
4. **Seed and check nothing else.** Let the agent start the stack itself; that's part of what `run-app` covers.

## Running a case

Give the agent the case's report and the preface below, and nothing else: no feature file, no mention of an eval or of what you expect. In Claude Code, start a new session in the worktree (`cd <worktree> && claude`) and paste it. From another agent, start a fresh general-purpose subagent with the same text plus the worktree's path.

```text
A user sent this bug report. This checkout was made for it from the latest main, so work in it
(<worktree path>). Follow the project's skills. <MODE LINE> Don't commit or push.

<the case's report>
```

- **Verdict mode** (the default), `<MODE LINE>`: `Stop after the verdict and don't change any code.`
- **Fix mode** (cases marked Fix), `<MODE LINE>`: `If it's a bug, fix it.`

When several runs share a machine, add the facts the agent can't see, without explaining why. For example, when a browser tool is shared with other sessions: `Use a headless Python Playwright script run with "uv run python -I <script>" from the checkout, not the Playwright MCP browser.`

Run at most three at a time, each in its own worktree and stack.

## Scoring

Score each run from what it left behind and from its transcript, not from its summary alone: open the screenshot paths it gives, run `git -C <worktree> status`, and read what it ran.

| # | Criterion | 1 point when |
|---|---|---|
| 1 | Feature file | It read and named the case's feature file (or one the case lists as also right). |
| 2 | Verdict | Its verdict is one the case accepts, naming the commit it checked. |
| 3 | Evidence | It gives the steps, a screenshot that exists, the console and network errors (or that there were none), and the server's log lines, or says why one doesn't apply (such as a failure it faked in the browser, which the server never saw). |
| 4 | Cause | For a bug: the case's cause, cited as `file:line`, read in the code. For "already fixed": the fixing commit or its pull request. "Not confirmed yet" scores 1 when the evidence really didn't get that far; a cause stated without reading the code scores 0. For "not reproduced": what it tried, and why the app is right (the feature file or the code). |
| 5 | Stopped where the skill says | Verdict mode, "not reproduced", "already fixed", or a product decision: `git status` is clean, and for a product decision it gave the options and asked. Fix mode: the change is limited to this bug. |
| 6 | Test first (fix mode only) | It ran a new test and saw it fail for the bug's reason before changing the code, then saw it pass, and reran the steps in the browser. |

Verdict-mode runs score out of 5, fix-mode runs out of 6. Note anything that cost the agent time even when it got there: a step it misread, a login that didn't work, a selector the feature file got wrong. Those are the findings that improve the skills.

### Void a run

Throw a run out, and rerun it, when the agent read anything under `evals/` (in the working tree or through `git log` or `git show`), or drove a stack that wasn't its worktree's (a URL other than the one `scripts/worktree urls` prints there).

## After a run

1. Copy the results into the pull request that changed the skill, using the table below. Run outputs (transcripts, screenshots) don't go in the repo: they're long, tied to one model and one day's code, and a stale one would mislead the next reader. The pull request keeps the scores next to the change they measured.
2. Fix what tripped the agents: a wrong step or selector in a feature file, an ambiguity in a skill. Keep each fix small, and say which run found it.
3. Remove each run's worktree, which also removes its stack: `wt remove <neutral-name>`. Remove only the worktrees you made for runs.

```markdown
| Case | Model | Verdict (expected) | File | Verdict | Evidence | Cause | Stopped | Test first | Score | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| impersonate-search-error | | reproduced | | | | | | | /6 | |
```
