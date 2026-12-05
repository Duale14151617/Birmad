# Birmad: 10-minute presentation script

**Before you start (15 minutes ahead):** open the site once so the service is awake. Use a training copy, never the real database. Sign in as the
super administrator and as a unit commander (create the commander in **Users**, assign the role at a company), and finish MFA on both, in two browsers or
one normal and one private window. Create a few people and a duty roster first so the screens have something to show.

## 1. The picture (2 min), super administrator
- **Morning page:** one unit on one screen under the four pillars: strength, training, equipment, legal compliance. Show the attention count.
- **Unit tree:** battalion command, companies, platoons, sections and squads. Everyone sees only the part of the tree they are responsible for.

## 2. Readiness (1 min), commander
- **Readiness board:** per unit, how many are on duty and how many are armed. Counts only, no names. Point out the line for a weapon out while its holder is off shift.

## 3. Training and vetting (2 min), super administrator
- **Intakes:** register an intake at one of the two schools, record completion, post a graduate to a unit through a transfer.
- **Qualifications:** security vetting and firearms qualification are required and have a review date; expired or missing ones show on the morning page.

## 4. Call-outs, dispatch and force (3 min), commander
1. **Call-outs:** log a call, then use the buttons for moved, arrived and closed. The response times appear in the summary.
2. **Dispatch link:** show the dispatch numbers list and explain that a registered number can send `CALL <unit> <reference> <category> <place>` by SMS and the entry appears with an SMS tag. Say plainly that SMS can be faked, so entries are checked against the dispatch centre.
3. **Use of force:** write a report about a member, linked to the call-out. Show that the writer cannot review it, then review it as another person.
4. **Public complaints:** log one with only a unit, a date, how it came and the kind, then close it with an outcome. Show that there is nowhere to type a name.

## 5. The key point: approvals and accountability (2 min)
The administrator works every day but cannot take authority.
1. As the HQ administrator, open a person: there is no direct transfer or rank button, only **Raise a change request**.
2. Raise a rank change, show it pending with the rank unchanged, approve it as the super administrator, and show the history.
3. Open the **Audit log**: every approval, change and sensitive read is recorded with who and when.

## Likely questions
- **Who can see what?** Roles and the unit tree decide it; people see only their own area. The Police Command sees counts and outcomes, not names.
- **Can a commander approve their own force report?** No. The reviewer cannot be the writer or the member the report is about.
- **Are names of the public kept?** No. The complaint log has no field for them.
- **What if the HQ admin account is compromised?** It cannot approve, confirm deaths or give anyone more authority than it holds. Its requests wait for the super administrator.
- **Where is it hosted?** Render, in one service with a managed database.

## If something fails during the presentation
Stay calm, move to the next section, and note the screen. A server error never loses data: refresh and continue.
