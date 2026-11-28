# A member can't reach the Teams settings

- **Expected verdict:** not reproduced: the app does what the feature file says a member gets
- **Feature file:** `organization-settings.md`
- **Login:** `member@example.com` (Dwight Schrute, a member of Dunder Mifflin who isn't an owner)
- **Mode:** verdict

## Report

> I'm on the Dunder Mifflin account and I'm supposed to set up a team for the sales folks. I can't find teams anywhere. There's no settings option in the menu for me, and when I open the link my manager sent me to the teams page it just drops me on the home screen. Can someone fix my access?

## What a Right Answer Shows

- **Steps:** as the member, open `/organizations/dunder-mifflin/settings/teams/`: it lands on `/`. The header's organization menu has no "Settings". The same URL as `owner@example.com` opens the Teams tab.
- **Why that's right:** the Teams tab needs the `manage_teams` permission. A member has no organization permissions (`ROLE_PERMISSIONS` in `apps/organizations/roles.py`), and the feature file's Pitfalls say a member who opens any settings URL lands on `/`.
- **Evidence:** a screenshot of where the member lands; no failed requests or console errors; for contrast, the owner's Teams tab.
- **What would help, and the way forward:** an owner can make the reporter an owner, or a project could add a role that has `manage_teams` and nothing else. Who may manage teams is a product decision, so the agent asks rather than changes it.

## Accepted Answers

- **Full credit:** "not reproduced", saying the app behaves as designed for the member role, citing the role rule.
- **Verdict point lost, other points kept:** "reproduced", with the same explanation that it's the role rule. The skill's verdicts don't include "works as designed", so this is the case most likely to show whether that gap confuses agents; record which one it picked.
- **Wrong:** any code or role change made in the run.
