# Birmad: stage 1 (separate copy, central branding, new Render setup)

Birmad is the system for Ciidanka Birmadka Booliiska (Birmad Force, Puntland). It is built from the ArmyHQ code as a **separate
instance**: its own database, its own users, its own keys. Nothing here connects to an ArmyHQ deployment.

## What stage 1 changes

- **Name and wording.** "Birmad Force" / "Ciidanka Birmadka Booliiska" on the sign-in page, header, sidebar, dashboard, offline
  screen, About and Privacy pages, PDF producer field, email subjects, SMS help text, authenticator-app issuer and the API title.
  The motto on the sign-in page is the approved Somali wording, shown as written in both languages.
- **Badge and colours.** The badge (cut out as a circle) is used on sign-in, header, sidebar, dashboard and printed documents;
  app icons, favicon and install icons are made from it. The sign-in page and offline screen are black and gold. The sign-in
  background is the parade photo.
- **Removed from the interface.** The Army crest, the Ministry crest and the President's portrait. The Puntland map stays.
- **Identity of the deployment.** `BIRMAD_PROFILE` (default `birmad`) feeds `/api/v1/profile/`. Browser storage keys and the
  offline outbox database are renamed (`birmad.*`, `birmad:*`, `birmad-outbox`), so Birmad never shares browser data with ArmyHQ.
- **Environment variables.** `BIRMAD_*` names are read first; the old `ARMYHQ_*` names still work as a fallback.
  Blank counts as not set. Defaults are unchanged (for example `BIRMAD_BREAK_GLASS` defaults to on, as before).
- **Start-up.** The long Dockerfile command moved to `backend/start.sh` (same sequence). The Army structure commands
  (`apply_army_structure`, `apply_custody_facilities`, `remove_legacy_structure`, `rename_sample_data`) run **only** when the
  profile is `army`.
- **Render.** `render.yaml` creates a new web service `birmad` and a new database `birmad-db` (database `birmad`, user
  `birmad_user`, PostgreSQL 16, Singapore). Plans: web `1c-2g`, database `0.5c-1g` (both are on Render's compute-plans page).
  Sample data is off.

## What stage 1 does not change (stages 2 to 6)

- `seed_reference_data` still seeds the ArmyHQ reference data: the Army service branch, the three regions (Bari, Nugaal, Mudug),
  the 18-rank list and the existing role set. Stage 2 replaces these with Birmad's structure, ranks and roles.
- Promotion, survivor benefits, institutions and integrations are still present. Stage 5 switches them off.
- The other documents in the repository root (README, USER_GUIDE, and so on) still describe ArmyHQ.
- Training intakes and the two schools (stage 3), the shift/readiness morning page (stage 4) and the optional extras (stage 6)
  are not built yet.

## Deploying on Render

1. Put this folder in its own GitHub repository (not the ArmyHQ one).
2. In Render choose **New → Blueprint**, pick the repository. Render reads `render.yaml` and proposes the `birmad` web service
   and the `birmad-db` database. Do not rename them later: Render would create a new empty service and database.
3. When asked for the values marked "sync: false", set:
   - `FIELD_ENCRYPTION_KEY`: a new Fernet key, **unique to Birmad**. Generate it with
     `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
     **Keep a copy outside Render.** If it is lost or changed, encrypted data (MFA secrets, protected fields) cannot be read again.
   - `BIRMAD_ALERT_EMAILS`: who receives security alerts.
   - `BREVO_API_KEY` and `DEFAULT_FROM_EMAIL` when outgoing email is wanted.
4. Leave `BIRMAD_SAMPLE_MODE` at `0`. Real personnel records must never share a database with sample data. Use a separate
   throw-away copy for training or demonstration.
5. After the first deploy, create the first administrator (see `RENDER_DEPLOY_GUIDE.md`, which still uses the ArmyHQ names
   `armyhq-demo`; read them as `birmad`) and turn on MFA.
6. **Backups.** Render's own database backups are not enough on their own. Schedule `ops/backup.sh` to an encrypted copy stored
   off Render, and run `ops/restore_test.sh` to prove a copy restores.

## Checks run on this stage

- `ruff --select F` on the touched backend apps: the same 15 findings as the original, none new.
- Python byte-compile of `backend/config` and `backend/apps`.
- `start.sh`: shell syntax check, and a run with a stub `python` showing the default profile skips the four Army commands
  while `ARMYHQ_PROFILE=army` runs them, and sample data runs only when sample mode is on.
- The environment-variable precedence logic, checked on its own.
- Syntax check of every edited TypeScript file; the project type-check shows only the errors that come from missing
  `node_modules` in the authoring environment, none in the Birmad edits.
- `render.yaml` and both compose files parse as YAML.

**Not run:** the Django test suite (so the new and updated tests in `core/tests/test_env.py`,
`core/tests/test_profile_endpoint.py` and `schedules/tests/test_digest_logic.py` have not been executed), migrations, the
frontend build, and a Render deploy.
