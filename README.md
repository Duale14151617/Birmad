# Birmad: management system for Ciidanka Birmadka Booliiska (Birmad Force, Puntland)

*Kordhinta tirada ciidanka, tayeynta aqooneed, taakulaynta qalabeed iyo ku taxnaanta sharciyeed.*

Birmad is the administrative and operations system of the Birmad Force, the armed-police rapid-response battalion of Puntland. It has its own
database, users, keys and Render deployment. It was built from the code base of Duuje / ArmyHQ and keeps that system's security design; where
the Birmad Force differs (organization, schools, vetting, call-outs), the code was changed to match. `docs/BIRMAD_STAGE1.md` and
`docs/BIRMAD_STAGES.md` record what was changed and why.

> **Status.** Birmad has **not been deployed or tested as a whole**. The code was written and checked in an environment without Django, a database
> or `npm`, so the Django test suite, the hand-written migrations, the front-end build and a Render deploy are all still to be run (see
> `LIMITATIONS.md`). The parts inherited from ArmyHQ ran on Render in that system.

**Stack:** Django 5 + Django REST Framework, PostgreSQL, React + TypeScript (Vite), one Docker image on Render. No PHP, XAMPP or WAMP.

## What Birmad does
| Area | What you can do |
|---|---|
| Sign-in and security | Session login with CSRF protection, lockout and throttling, authenticator-app MFA (mandatory for privileged roles), forced password change, "sign out everywhere". |
| Access control | Users, roles and scoped assignments (a unit and everything below it, validity dates). Deny by default; every check is made on the server. |
| Organization | Battalion command, companies (Urur), platoons (Horin), sections (Koox), squads (Unug) and offices, built by `apply_birmad_structure`; governed structure changes (proposed by one person, approved by another). |
| Personnel and ranks | Records with effective-dated history, transfers, duplicate detection, CSV import preview and commit. The 16 ranks (`BF-01` to `BF-16`), the same ranks as the army, in English and Somali. Pay by Sahal and by bank is recorded in the payroll module. |
| Training and schools | Training intakes at the two schools, "Dugsiga Tababarka Ciidanka Difaaca Godod" and "Kulliyada Tababarka Ciidanka Boliiska Carmo": register an intake, record completion, post graduates to a unit. Security vetting and firearms qualification are required qualifications with a review date. |
| Equipment | Weapon register and custody, ammunition ledger, stock and tracked assets, vehicles with service and incident logs. |
| Readiness | Readiness board: per unit, how many are on duty and how many are armed (counts only, no names), from the duty roster and weapon custody. |
| Call-outs | The call-out log: each dispatch to an incident with the times between steps. Dispatch link: call-outs created from SMS sent by registered 911 dispatch numbers. |
| Use of force | A short report each time a weapon is fired or force is used, about one member, linked to the call-out and the weapon, reviewed once by someone independent. |
| Public complaints | Counts, categories and outcomes only. No name, phone number or free text about the public or a member is stored. |
| Morning page | One unit on one screen under the four pillars: strength, training, equipment, legal compliance. |
| Payroll | Payroll runs, salary profiles, payments and arrears, each step needing a different person. |
| Audit | Append-only audit log with correlation IDs; sensitive reads are audited. |
| Interface | English and Somali, light and dark mode, desktop and phone. |

Switched off for Birmad: promotion eligibility and survivor benefits (`BIRMAD_PROFILE=birmad`; set `army` to bring them back).

## Run it locally
Needs Python 3.12, Node 20+, PostgreSQL 16 (or Docker: `docker compose -f docker-compose.local.yml up`, see `docs/DOCKER_WINDOWS11.md`).

```bash
cp .env.example backend/.env          # fill DJANGO_SECRET_KEY and FIELD_ENCRYPTION_KEY (commands are in the file)
cd backend && pip install -r requirements-dev.txt
python manage.py migrate && python manage.py createcachetable
python manage.py seed_reference_data   # permissions, roles, branch, ranks, schools, qualifications
python manage.py apply_birmad_structure --apply --companies 2
python manage.py create_hq_admin --username admin --full-name "Admin" --role super_admin
python manage.py runserver
cd ../frontend && npm ci && npm run dev   # http://localhost:5173
python manage.py test                       # backend tests (from backend/)
cd frontend && npm test && npm run typecheck && npm run lint
```

## Deploy on Render
`render.yaml` is a Blueprint: a web service `birmad` and a database `birmad-db`, both on paid plans on purpose (the free web plan sleeps and the free
database expires). The container runs `migrate`, `createcachetable`, then in the background `seed_reference_data`, `apply_birmad_structure --apply`
and a duplicate-identity check, and starts gunicorn. See `RENDER_DEPLOY_GUIDE.md` and `docs/DEPLOY_ROLLBACK.md`.

| Variable | Effect |
|---|---|
| `FIELD_ENCRYPTION_KEY` | Encrypts MFA secrets and sensitive fields. Keep it safe; losing it makes them unreadable. |
| `BIRMAD_PROFILE` | `birmad` (default) or `army`. |
| `BIRMAD_COMPANIES` | Companies built under the battalion at start-up (default 2). Raising it only adds. |
| `BIRMAD_SAMPLE_MODE=1` | Creates synthetic accounts for training (password from `BIRMAD_SAMPLE_PASSWORD`). Its sample units and people are still shaped like the army, so leave it at 0 for production. |
| `BIRMAD_BREAK_GLASS` | Super-administrator override of "must be a different person" rules (on by default; every use is audited). See `SECURITY.md`. |
| `BIRMAD_ALERT_EMAILS` | Comma-separated addresses for security alerts. |
| `SMS_ENABLED`, `SMS_INBOUND_TOKEN` | Needed for SMS (strength counts, the dispatch link). The token must be at least 24 characters. |
| `PERSONNEL_EXPORT_ENABLED`, `REPORT_EXPORT_ENABLED`, `INTEGRATIONS_ENABLED` | Stay 0 until the force approves them. |

The older `ARMYHQ_*` names still work, so an existing deployment needs no change; the `BIRMAD_*` name wins when both are set.

## Documentation
`USER_GUIDE.md` (first sign-in), `USER_ACCOUNTS_GUIDE.md`, `RENDER_DEPLOY_GUIDE.md`, `SECURITY.md`, `LIMITATIONS.md`, `PRESENTATION_SCRIPT.md`,
`docs/BIRMAD_STAGES.md` (what Birmad adds), `docs/SETUP.md`, `docs/RUNBOOK.md` (backup, restore, incidents), `docs/ROLE_CATALOGUE.md`, `CHANGELOG.md`.
Documents written before Birmad (older change reports, `MERGE_NOTES.md`, `DELIVERY_REPORT.md`) describe the ArmyHQ code base and are kept as history.
