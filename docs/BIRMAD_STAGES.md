# Birmad: stages 2 to 6

Read `BIRMAD_STAGE1.md` first (separate copy, branding, Render). This file covers what the later stages added. Where a decision was
open, the default used is listed at the end so it can be changed.

## Stage 2: structure, ranks, roles (Birmad profile only)

- `seed_reference_data` under the `birmad` profile creates the **BIRMAD** service branch (Ciidanka Birmadka Booliiska), **no regions**,
  the system headquarters named "Birmad Command", the **first 16 Army ranks** (codes `BF-01` to `BF-16`, approved), and every role
  except the Army-only ones (`regional_chief`, `regional_commander`, `ministry_viewer`, `survivor_officer`) and the regional appointment.
- `python manage.py apply_birmad_structure [--apply] [--companies N]` builds (dry run unless `--apply`; idempotent; additive):
  Birmad battalion command (Guuto) with operations and personnel staff; N companies (Urur); per company four headquarters offices
  (Military Staff, Logistics, Medical, Finance); two platoons (Horin) each with three offices (military administration, logistics,
  financial administration) and three squads (Koox); two units (Unug) per squad. Two companies give 24 units, 12 squads, 4 platoons.
  `start.sh` runs it on every start with `BIRMAD_COMPANIES` (default 2), so raising the number adds companies and never removes any.
- The placement rule now lets the BIRMAD branch command sit directly under the system headquarters, as the Army's does.
- The Police Command (Garowe) is not a unit. It is a login: give it the existing `command_authority` role, which is read-only.

## Stage 3: training intakes and the two schools

- New: `TrainingSchool` (seeded with *Dugsiga Tababarka Ciidanka Difaaca Godod* and *Kulliyada Tababarka Ciidanka Boliiska Carmo*),
  `Intake`, `IntakeMember` (migration `training/0003_intakes`). API under `/api/v1/training/schools/` and `/api/v1/training/intakes/`.
- Registering an intake needs both `training.manage` and `personnel.manage` at the holding unit, because it creates personnel records.
  It creates the whole list in one step or none of it. Recruits are registered at the lowest approved rank of the branch unless a rank is given.
- Closing training (completed, failed, withdrawn) is per person or for everyone still training. **Posting is the existing transfer**:
  a completed person counts as *posted* once their unit is no longer the intake's holding unit, so posting keeps its approval step.
- New page **Intakes** (training group) with the register form, per-intake detail and the school list.

## Stage 4: morning page

The page is grouped under the four pillars, each with its approved Somali name: *Kordhinta tirada ciidanka* (attendance, people in training,
completed but not posted), *Tayeynta aqooneed* (qualifications), *Taakulaynta qalabeed* (weapons not returned, open call-outs, vehicles),
*Ku taxnaanta sharciyeed* (items coming due, service ends, record quality). "Completed training, not posted" and "weapons not returned from
before today" count towards the "needs attention" total.

## Stage 5: modules switched off

- Promotion and survivor benefits: their permissions are removed from every role at the point permissions are worked out, so the server
  refuses their endpoints and the app hides their pages. `BIRMAD_PROMOTION_ENABLED=1` / `BIRMAD_SURVIVOR_ENABLED=1` bring one back.
- Institutions: the page and the strip on the organization page are removed.
- Integrations: already off by default (`INTEGRATIONS_ENABLED=0` in `render.yaml`); the menu entry now shows only when they are on.

## Stage 6: extras

- **Post and shift roster**: already in the system (duty roster with day, night, standby, off and a post per person). Not rebuilt.
- **Firearm issue and return**: already in the system as a chain of custody. The morning page now counts weapons still out from before today.
- **Call-out log** (new app `callouts`, migration `0001`): each dispatch with received, moved, arrived and closed times, location, members
  sent and outcome; response-time medians; steps cannot skip or be rewritten. Permissions `callouts.view` / `callouts.manage`.

## Readiness board and vetting (added after stage 6)

- **Readiness board** (`GET /api/v1/readiness/`, page *Readiness*): for a unit, one row per unit directly under it and a total: serving, on duty
  now, armed on duty, unarmed on duty, on standby, not on shift, and "armed but not on duty" (a weapon out with someone who is not on the shift in
  force, shown in red). Figures come from the existing duty roster and weapon custody. Counts only, no names or serial numbers. It has its own
  permission, `readiness.view`, so the Police Command login (`command_authority`) sees readiness without seeing the roster or the weapon register.
  Day shift is 06:00 to 18:00 local time, night is the rest, and a night shift belongs to the date it started (at 02:00 the night shift of the
  previous date is in force). Change the hours with `BIRMAD_DAY_SHIFT_START_HOUR` / `BIRMAD_DAY_SHIFT_END_HOUR`. The board is only as good as the
  roster: if nobody is rostered it says so.
- **Vetting**: built on the existing qualifications feature rather than as a second system. Under the Birmad profile two required qualifications are
  seeded: **Security vetting** (valid 24 months) and **Firearms qualification** (valid 12 months). Record, renew and revoke them on the Qualifications
  page. Missing, lapsed, revoked and expiring ones show on the morning page under *Tayeynta aqooneed*. Limits: a new deployment shows everyone as
  "missing" until records are entered, and the Qualifications page is visible to anyone with `training.view` in scope, so keep the reference
  number and note free of vetting details.

## Defaults chosen where you had not answered

| Question | Default used | Where to change |
|---|---|---|
| Number of companies | 2 | `BIRMAD_COMPANIES` |
| Ranks | first 16 (the last two are appointments) | `BIRMAD_RANKS` in `apps/ranks/catalogue.py` |
| Shift pattern | the existing day / night / standby / off roster | none built |
| What the Police Command sees | read-only `command_authority` role | role assignment |
| Firearms drawn and returned each shift | yes, existing custody chain | none |
| Day and night shift hours | 06:00 to 18:00 and the rest | `BIRMAD_DAY_SHIFT_START_HOUR`, `BIRMAD_DAY_SHIFT_END_HOUR` |
| Vetting and firearms validity | 24 and 12 months | Qualifications page |

## Not done, and Somali to confirm

- The company structure names are the wording you supplied. The names of the battalion staff offices, the Somali interface text I wrote
  (intakes, call-outs, morning page lines, sign-in lines) and the English labels are working translations: please have a Somali speaker read them.
- Intake numbers are not yet shown on each person's own record.
- The root documents (USER_GUIDE and others) still describe ArmyHQ.
- `seed_sample_data` still builds Army-shaped sample data; leave `BIRMAD_SAMPLE_MODE` at 0.

## Dispatch link by SMS

The 911 dispatch centre can send SMS, so call-outs can be logged from a message: `CALL <unit> <reference> <category> [place]`, for example
`CALL U3 911-0042 robbery Garowe market`. `<unit>` is `HQ` or `U<n>` (battalion unit codes `BIRMAD-HQ`, `BIRMAD-U3`).

- Only a registered dispatch number is accepted. Numbers are added and switched off on the Call-outs page by someone whose call-out right covers the
  top unit (`callouts.manage`). This register is separate from the strength-report phones, so a post phone cannot log a call-out.
- A message creates the entry only (time received = time of the message). Moved, arrived and closed are still recorded in the app.
- The same reference for the same unit within 24 hours is treated as a resend and not logged twice. Anything wrong (unknown number, unknown unit)
  gets the same generic reply.
- Call-outs made this way are marked SMS in the log and carry `sms:<label>` as the creator. The existing per-phone limit of 20 messages an hour applies.
- SMS is not encrypted and numbers can be faked, so check logged calls against the dispatch centre's own record. If the centre can later send a
  structured feed (HTTP), only the receiving side would change; the call-out rules stay as they are.
- `CALL` is deliberately not listed in the reply to `HELP`.

## Use-of-force and weapon-discharge reports

Page "Use of force" (next to Call-outs). A report is about one member, with kind (weapon fired in an operation, warning shot, accidental discharge,
physical force, other force), time, rounds fired for a discharge, injuries, death, a short statement (up to 1000 characters), an optional link to a
call-out and an optional weapon.

- The unit of the report is the member's unit, not chosen by the writer. A weapon can be attached only if it was issued to that member at that time
  (from the weapon custody record).
- Review happens once: "within policy" or "refer for inquiry" (a note is required to refer). The reviewer may not be the person who wrote the report
  nor the member it is about. This follows the same principle as the existing approval flow (no one approves their own entry); it is a separate,
  simple step and does not run through the configurable Reports engine, which holds only numbers.
- Permissions: `force.view`, `force.report`, `force.review`. Unit commanders hold all three, the Police Command only `force.view`, and the
  administrator role gets them with the rest. `force.` permissions count as sensitive, so holders are asked for two-step sign-in like other
  sensitive roles. Every view of the list or a report is audited.
- The morning page shows "Force reports awaiting review" to those who can review, and counts it in the attention figure.
- Reports cannot be edited or deleted after submission; a correction is a new report.

## Public-complaint log

Page "Public complaints". Each entry is: unit, date received, how it came (in person, phone, letter, SMS, other), kind (conduct, use of force,
property, slow response, corruption, other) and, once closed, the outcome (substantiated, not substantiated, resolved, referred, withdrawn) with the
closing date. The page shows totals, open count, counts by outcome and the median days to close.

- **No names.** There is no field for the complainant's name, phone, ID or any free text, and none about the member complained of. The API ignores
  extra fields, and a test checks the table has none. The case file itself is kept outside the system.
- Closing happens once. Permissions: `complaints.view` (unit commanders, Police Command) and `complaints.manage` (unit commanders), audited on list and on every change.

## Training copy

`python manage.py seed_birmad_training --people 300` fills a copy of the system with invented people shaped like the battalion: two companies, platoons, a duty roster covering the current week, weapons issued to some of the roster, firearms qualifications and security vetting at mixed dates, and a handful of call-outs, force reports and complaints. Everything it creates carries the `TRN-` prefix, so `--delete` removes it and nothing else. Rerunning refreshes the roster window.

- On Render, set `BIRMAD_TRAINING_DATA=300` (the number of invented people) and redeploy; start-up runs the command. With the variable unset it does nothing and never deletes, so real `TRN-` records on a production copy are safe.
- Use it on a separate, throw-away deployment, not the one that holds real records. The people are invented but sit in the same tables.

## Weekly command report

Page "Weekly command report" and `GET /api/v1/command-report/` (screen) and `/command-report/pdf/` (PDF), for a unit and everything below it, for the seven days ending on a chosen date. Sections: readiness now (serving, on duty, armed, standby, weapon out while off shift); call-outs received, still open, median minutes to move and to arrive, by kind; force reports by kind, injuries, deaths, reviews and those awaiting review; public complaints received, closed, open and closed by outcome.

- Counts only. No names, service numbers, serial numbers or complainants appear, so a printed or emailed copy can go to a commander with no login.
- Permission `commandreport.view` (unit commanders and the Police Command; administrators with the rest), checked against the chosen unit. Each view and download is audited. The week cannot end in the future.
- It is made on request; nothing is sent automatically, so someone downloads it and sends it on.

## Checks run

- `ruff --select F` over the whole backend: same findings as the original, none new (compared file by file).
- Byte-compile of the backend; `sh -n start.sh`; the stub run of `start.sh` for both profiles.
- Standalone logic tests run and passed: environment precedence, intake rules, call-out rules, morning attention count, Birmad structure plan
  (counts, unique codes, parents first, field lengths for up to 12 companies), and the readiness shift and tally rules, the force-report rules, the `CALL` message parser and the complaint rules and tallies.
- Syntax check of every edited or new TypeScript file; project type-check shows only the errors caused by missing `node_modules` here.
- English and Somali interface keys match one for one.

**Not run:** the Django test suite, so these tests are written but unexecuted: `organization/tests/test_birmad_structure.py`,
`training/tests/test_intakes.py`, `callouts/tests/test_api.py`, `callouts/tests/test_dispatch_force_api.py`, `callouts/tests/test_complaint_api.py`, `callouts/tests/test_command_report_api.py`, `core/tests/test_training_data.py`, `dashboard/tests/test_readiness_api.py`, `accounts/tests/test_disabled_modules.py`, and the edited
`core/tests/test_env.py`, `test_profile_endpoint.py`; also not run: migrations (`training/0003`, `callouts/0001` to `0003` and `callouts/0002`, all hand-written), the frontend
build, and a Render deploy. Run `python manage.py test` and `makemigrations --check` first; a failure there is more likely than in the logic above.
