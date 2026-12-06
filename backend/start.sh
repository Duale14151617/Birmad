#!/bin/sh
# Container start-up (run as the unprivileged app user, see the Dockerfile).
# Same sequence the one-line CMD ran before; only migrate runs before the web server starts, and the idempotent
# seeding runs in the background right after, so the port opens in seconds. A failed migrate still stops the container.
#
# Profile: BIRMAD_PROFILE, else ARMYHQ_PROFILE, default "birmad". The Army structure commands run only for "army".
# Birmad: apply_birmad_structure builds the battalion command and BIRMAD_COMPANIES companies (default 2); raising it later only adds.
# Sample data: BIRMAD_SAMPLE_MODE, else ARMYHQ_SAMPLE_MODE, else ARMYHQ_DEMO_MODE (off by default).

first() { # first NAME...: value of the first variable that is set and not empty
  for n in "$@"; do
    eval "v=\${$n:-}"
    if [ -n "$v" ]; then printf %s "$v"; return; fi
  done
}

PROFILE=$(first BIRMAD_PROFILE ARMYHQ_PROFILE | tr 'A-Z' 'a-z'); PROFILE=${PROFILE:-birmad}
SAMPLE=$(first BIRMAD_SAMPLE_MODE ARMYHQ_SAMPLE_MODE ARMYHQ_DEMO_MODE | tr 'A-Z' 'a-z'); SAMPLE=${SAMPLE:-0}

python manage.py migrate --noinput || exit 1
python manage.py createcachetable || exit 1
if [ -n "$RESET_MFA_USERNAME" ]; then python manage.py reset_mfa --username "$RESET_MFA_USERNAME" || true; fi

(
  python manage.py seed_reference_data &&
  if [ "$PROFILE" = "birmad" ]; then
    python manage.py apply_birmad_structure --apply --companies "${BIRMAD_COMPANIES:-2}"
  fi &&
  if [ "$PROFILE" = "army" ]; then
    python manage.py apply_army_structure --apply &&
    python manage.py apply_custody_facilities &&
    python manage.py remove_legacy_structure --apply --purge &&
    python manage.py rename_sample_data --apply
  fi &&
  # Training copy only: BIRMAD_TRAINING_DATA=300 adds invented battalion data (and refreshes the duty roster); 0 removes it; unset does nothing.
  if [ "$PROFILE" = "birmad" ]; then python manage.py seed_birmad_training --from-env; fi &&
  # First administrator without a shell: set BIRMAD_ADMIN_USERNAME and BIRMAD_ADMIN_PASSWORD (and optionally BIRMAD_ADMIN_FULL_NAME).
  # Created only if that username does not exist yet; remove both variables after the first sign-in.
  if [ -n "${BIRMAD_ADMIN_USERNAME:-}" ] && [ -n "$(first BIRMAD_ADMIN_PASSWORD ARMYHQ_ADMIN_PASSWORD)" ]; then
    python manage.py create_hq_admin --username "$BIRMAD_ADMIN_USERNAME" --full-name "${BIRMAD_ADMIN_FULL_NAME:-Administrator}" --role super_admin \
      || echo 'First administrator not created (it may already exist).'
  fi &&
  case "$SAMPLE" in
    1|true|yes|on) python manage.py seed_sample_data && python manage.py seed_test_personnel --from-env ;;
    *) echo 'Sample mode is off: skipping sample data.' ;;
  esac &&
  python manage.py report_duplicate_identities
) || echo 'Background seeding stopped early - see messages above' &

exec python -m gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-10000} --workers 2 --timeout 60 --access-logfile -
