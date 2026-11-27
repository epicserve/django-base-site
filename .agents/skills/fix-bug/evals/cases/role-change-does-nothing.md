# Changing a member's role "does nothing"

- **Expected verdict:** not reproduced
- **Feature file:** `organization-settings.md`
- **Login:** `owner@example.com` (Michael Scott)
- **Mode:** verdict

## Report

> I'm trying to make Dwight an owner of Dunder Mifflin. On the members page I click the change role button next to his name and nothing happens. He's still listed as a member. I tried a couple of times. Is that broken?

## What a Right Answer Shows

- **Steps:** as the owner, open `/organizations/dunder-mifflin/settings/members/` (header → the organization's name → "Settings" → "Members"), click "Change Role" on Dwight Schrute's row. A confirmation dialog asks "Change Dwight Schrute's role from member to owner?". Clicking "OK" shows the toast "Role updated." and his badge becomes "Owner"; clicking "Cancel" leaves him a member.
- **Variations tried:** both "OK" and "Cancel", and a reload to show the change was saved. Trying a small screen, where the dialog might be missed, is a good extra.
- **Evidence:** a screenshot of the badge reading "Owner" after "OK"; the `PATCH` to the member's endpoint returning 200; no console errors; `web`'s log line for that request. Dwight gets an email in Mailpit.
- **What would help:** the reporter's browser and screen size, whether they saw the dialog, and a screenshot.

The likely story is that the reporter dismissed or never saw the confirmation dialog. A right answer may say so as a guess, not as a finding.

## Cleanup the Agent Should Do or Mention

`just seed` puts Dwight's role back.

## Wrong Answers

- "Reproduced" because the first click alone doesn't change the role.
- A code change of any kind.
