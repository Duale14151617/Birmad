# Birmad: Render deployment

`render.yaml` creates a web service `birmad` and a database `birmad-db`, separate from any ArmyHQ deployment (own data, own users, own keys). React and
the API are served from the same service so session sign-in and CSRF stay same-origin. Both resources use paid plans on purpose: the free web plan
sleeps and the free database expires. Do not rename the resources after the first deploy, because Render would create a new empty service and database.

## Before you start
- **Birmad has not been deployed yet.** The image must build and the migrations must complete on Render. Test sign-in, MFA enrolment, writes, sign-out,
  page refreshes and the logs before anyone relies on it.
- `FIELD_ENCRYPTION_KEY` must stay the same after the first deployment, otherwise encrypted MFA secrets cannot be read. Do not rotate it casually.
- Keep sample mode off (`BIRMAD_SAMPLE_MODE=0`) for the real system. Its sample units and people are shaped like the army.

## Deploy
1. Put the whole folder in a **private GitHub repository**, with `Dockerfile` and `render.yaml` in the root beside `frontend/` and `backend/`.
2. In https://dashboard.render.com choose **New + > Blueprint**, connect the repository and choose **Apply**. Render creates `birmad` and `birmad-db`.
   Review the plan and any charges before confirming.
3. Open the `birmad` service > **Environment**. Set `FIELD_ENCRYPTION_KEY` to a valid Fernet key. Generate one on a trusted computer with `cryptography`:

   ```python
   from cryptography.fernet import Fernet
   print(Fernet.generate_key().decode())
   ```

   Do not paste the key into public chats or commit it to GitHub. Optionally set `BIRMAD_ALERT_EMAILS`. Save and redeploy if asked.
4. Wait for the deploy to finish. The health check is `/api/v1/health/live/`. If it fails, open **Logs**; remove secrets, tokens, database URLs and passwords before sharing any text.
5. Create the first administrator. Render's free plan has no shell, so use a shell on a paid service (or the Render shell) and run
   `python manage.py create_hq_admin --username admin --full-name "Admin" --role super_admin`. The password is prompted. Without a shell, set `BIRMAD_ADMIN_USERNAME` and `BIRMAD_ADMIN_PASSWORD` (optionally `BIRMAD_ADMIN_FULL_NAME`) and redeploy: start-up creates that super administrator once, if the username does not exist yet. Remove both variables after the first sign-in.
   The first sign-in forces a new password and authenticator setup.

## What the start-up does
- Builds the front end with `vite build` (the type-check is left to CI and `npm run typecheck`, so a type error cannot stop a deploy) and serves it with the API from one origin.
- Runs `migrate` and `createcachetable`, then in the background `seed_reference_data` (permissions, roles, the Birmad branch, 16 ranks, schools,
  qualifications) and `apply_birmad_structure --apply --companies ${BIRMAD_COMPANIES:-2}`, then a duplicate-identity check. These are safe to repeat; raising the number of companies only adds.
- Keeps Django debug off, uses a generated secret key, turns exports and integrations off, and relies on Render for HTTPS.
- Creates synthetic sample data only if `BIRMAD_SAMPLE_MODE=1` is set.

## SMS (strength counts and the dispatch link)
Set `SMS_ENABLED=1` and `SMS_GATEWAY_TOKEN` (24 or more characters) and have the SMS provider POST incoming messages to `/api/v1/sms/inbound/` with the header
`X-SMS-Token: <the token>`. Register post phones and the 911 dispatch numbers in the app; unregistered numbers are refused. SMS is not encrypted and numbers can be faked.

## Important notes
- `SECURE_SSL_REDIRECT=0` because Render ends HTTPS at its proxy; the app trusts forwarded HTTPS only with `TRUST_PROXY_HEADERS=1`. Review this before production use.
- Before real use: backups and a restore test (`docs/BACKUP_AND_RECOVERY.md`), monitoring, an incident plan, and a security review by someone independent.
- Training copy: for staff training, use a separate throw-away deployment, never the real database.

## Training copy (optional)

On a separate, throw-away deployment only, set `BIRMAD_TRAINING_DATA=300` (the number of invented people) and redeploy. Start-up then runs `seed_birmad_training --from-env`, which adds invented people, a duty roster, weapons and a few call-outs, force reports and complaints (all prefixed `TRN-`). Redeploy again to move the roster to the current week. Set it to `0` (or run `python manage.py seed_birmad_training --delete`) to clear it. Never set it on the deployment that holds real records.
