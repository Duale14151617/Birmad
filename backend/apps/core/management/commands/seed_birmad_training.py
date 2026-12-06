"""Battalion-shaped invented data for a TRAINING copy of Birmad: people, ranks, a duty roster, weapons in custody, vetting and firearms
qualifications in every state, call-outs, force reports and complaints. Clearly tagged and removable in one go.

  python manage.py seed_birmad_training --people 300     add (idempotent: tops up to 300) and refresh the duty roster around today
  python manage.py seed_birmad_training --delete         remove everything this command made
  python manage.py seed_birmad_training --from-env       used at container start: BIRMAD_TRAINING_DATA=300 adds; 0 removes; unset does nothing

Use it on a throw-away training deployment, never on the real one. Identification: people have service numbers TRN-0001..., weapons TRNW-0001...,
and call-outs, force reports and complaints carry the creator name "training", so real records are never touched. The roster covers the
week before and the days after the day it runs, so run it again (or redeploy with the variable set) to refresh "today".
All names and numbers are invented.
"""
import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.organization.models import OrganizationalUnit as OU
from apps.personnel import services as svc
from apps.personnel.management.commands import seed_test_personnel as names
from apps.personnel.models import Personnel
from apps.ranks.models import Rank

PREFIX = "TRN-"
WEAPON_PREFIX = "TRNW-"
CREATOR = "training"
STATUS = ["active"] * 17 + ["on_leave"] * 2 + ["suspended"]
WEIGHTS = [14, 12, 10, 9, 8, 7, 6, 5, 5, 4, 3, 3, 2, 2, 1, 1]
CATEGORIES = ["robbery", "assault", "traffic", "disturbance", "theft", "fire", "missing-person"]
PLACES = ["Garowe market", "Bosaso port road", "Galkayo junction", "Qardho roundabout", "Burtinle checkpoint", "Eyl coast road"]


def _units():
    """Where people are posted: platoons (BIRMAD-U<n>-H<h>) and the command itself. Falls back to any Birmad unit."""
    platoons = list(OU.objects.filter(code__regex=r"^BIRMAD-U\d+-H\d+$", active=True).order_by("code"))
    hq = OU.objects.filter(code="BIRMAD-HQ", active=True).first()
    if not platoons or hq is None:
        raise CommandError("The Birmad structure is missing. Run apply_birmad_structure --apply first.")
    return platoons, hq


def add_people(count):
    platoons, hq = _units()
    ranks = list(Rank.objects.filter(branch__code="BIRMAD", active=True).order_by("sort_order")[:16])
    if not ranks:
        raise CommandError("Birmad ranks are missing. Run seed_reference_data first.")
    have = set(Personnel.objects.filter(service_number__startswith=PREFIX).values_list("service_number", flat=True))
    taken = set(Personnel.objects.values_list("name_key", flat=True))
    pool = names._candidates(count + 400, seed=777)
    rng, today, created, ni = random.Random(5), date.today(), 0, 0
    homes = platoons * 1 + [hq] * max(1, len(platoons) // 6)  # a few people at the command, the rest in the platoons
    with transaction.atomic():
        for i in range(1, count + 1):
            number = f"{PREFIX}{i:04d}"
            if number in have:
                continue
            while svc.normalize_name(pool[ni]) in taken:
                ni += 1
            name = pool[ni]
            ni += 1
            taken.add(svc.normalize_name(name))
            rank = ranks[(i - 1) % len(ranks)] if i <= len(ranks) else rng.choices(ranks, weights=WEIGHTS[:len(ranks)])[0]
            svc.create_personnel(None, full_name=name, phone=f"+252906{i:06d}", service_number=number, org_unit=homes[(i - 1) % len(homes)],
                                 rank=rank, status=rng.choice(STATUS), effective_date=today - timedelta(days=rng.randint(30, 1500)),
                                 reason="Training record (invented)", allow_draft_rank=True)
            created += 1
    return created


def refresh_roster(days_back=7, days_ahead=3):
    """Day, night and off rotation, with a rare standby, for every serving training person. Rewrites the window, so it can be re-run."""
    from apps.leave.models import RosterShift
    today = date.today()
    people = list(Personnel.objects.filter(service_number__startswith=PREFIX, status="active").order_by("service_number"))
    n = 0
    with transaction.atomic():
        for idx, p in enumerate(people):
            for off in range(-days_back, days_ahead + 1):
                d = today + timedelta(days=off)
                k = (idx + d.toordinal()) % 3
                shift = "standby" if (idx + d.toordinal()) % 23 == 0 else ("day", "night", "off")[k]
                RosterShift.objects.update_or_create(personnel=p, duty_date=d, defaults={"org_unit": p.org_unit, "shift": shift, "post": "", "set_by_username": CREATOR})
                n += 1
    return n


def add_weapons():
    """About 7 in 10 serving training people hold a rifle; a few more sit in stock at the command."""
    from apps.logistics.models import Asset, InventoryCategory
    from apps.weapons.models import WeaponCustody, WeaponDetail
    cat = InventoryCategory.objects.filter(code__startswith="weapon", kind="asset").order_by("code").first()
    if cat is None:
        raise CommandError("No weapon category exists. Run seed_reference_data first.")
    _, hq = _units()
    rng, now = random.Random(9), timezone.now()
    have = set(Asset.objects.filter(identifier__startswith=WEAPON_PREFIX).values_list("identifier", flat=True))
    held = set(WeaponCustody.objects.filter(asset__identifier__startswith=WEAPON_PREFIX, returned_at__isnull=True).values_list("personnel_id", flat=True))
    added, n = 0, len(have)
    with transaction.atomic():
        for p in Personnel.objects.filter(service_number__startswith=PREFIX, status="active").select_related("org_unit").order_by("service_number"):
            if p.pk in held or rng.random() > 0.7:
                continue
            n += 1
            serial = f"{WEAPON_PREFIX}{n:04d}"
            if serial in have:
                continue
            a = Asset.objects.create(category=cat, org_unit=p.org_unit, identifier=serial, description="Training rifle (invented)",
                                     status="issued", issued_to_unit=p.org_unit)
            WeaponDetail.objects.create(asset=a, weapon_type="Assault rifle", make_model="Training model", caliber="7.62x39", condition="serviceable")
            c = WeaponCustody.objects.create(asset=a, personnel=p, issued_by_username=CREATOR, authority_ref="Training data",
                                             issue_condition="serviceable", status_before="in_stock")
            WeaponCustody.objects.filter(pk=c.pk).update(issued_at=now - timedelta(days=rng.randint(3, 120)))
            added += 1
        for _ in range(max(0, 6 - len([h for h in have if Asset.objects.filter(identifier=h, status="in_stock").exists()]))):
            n += 1
            a = Asset.objects.create(category=cat, org_unit=hq, identifier=f"{WEAPON_PREFIX}{n:04d}", description="Training rifle in stock (invented)", status="in_stock")
            WeaponDetail.objects.create(asset=a, weapon_type="Assault rifle", make_model="Training model", caliber="7.62x39", condition="serviceable")
            added += 1
    return added


def add_qualifications():
    """Vetting and firearms qualification in every state: about 70% valid, 10% expiring soon, 10% expired, 10% missing."""
    from apps.training.models import PersonQualification, Qualification
    quals = list(Qualification.objects.filter(code__in=["VETTING", "FIREARMS"]))
    if not quals:
        raise CommandError("Qualifications are missing. Run seed_reference_data first.")
    rng, today, n = random.Random(13), date.today(), 0
    with transaction.atomic():
        for p in Personnel.objects.filter(service_number__startswith=PREFIX).order_by("service_number"):
            for q in quals:
                if PersonQualification.objects.filter(personnel=p, qualification=q).exists():
                    continue
                span = timedelta(days=30 * (q.valid_months or 12))
                roll = rng.random()
                if roll < 0.10:
                    continue  # missing
                if roll < 0.20:
                    expires = today - timedelta(days=rng.randint(5, 120))
                elif roll < 0.30:
                    expires = today + timedelta(days=rng.randint(5, 40))
                else:
                    expires = today + timedelta(days=rng.randint(60, int(span.days)))
                PersonQualification.objects.create(personnel=p, qualification=q, awarded_on=expires - span, expires_on=expires,
                                                   ref="Training data", created_by_username=CREATOR)
                n += 1
    return n


def add_activity():
    """Call-outs, force reports and complaints, once (skipped if the training ones already exist)."""
    from apps.callouts.models import CallOut, ForceReport, PublicComplaint
    if CallOut.objects.filter(created_by_username=CREATOR).exists():
        return 0
    platoons, _ = _units()
    companies = sorted({p.parent for p in platoons if p.parent_id}, key=lambda u: u.code) or platoons
    rng, now, made = random.Random(21), timezone.now(), 0
    callouts = []
    with transaction.atomic():
        for i in range(1, 15):
            unit = companies[(i - 1) % len(companies)]
            got = now - timedelta(days=rng.randint(0, 9), hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
            resp = got + timedelta(minutes=rng.randint(2, 8))
            arr = resp + timedelta(minutes=rng.randint(6, 20))
            closed = arr + timedelta(minutes=rng.randint(30, 120))
            open_one = i == 14
            c = CallOut.objects.create(org_unit=unit, reference=f"{PREFIX}911-{i:04d}", category=rng.choice(CATEGORIES), location=rng.choice(PLACES),
                                       received_at=got, responded_at=None if open_one else resp, arrived_at=None if open_one else arr,
                                       closed_at=None if open_one else closed, members_sent=rng.randint(3, 8),
                                       outcome="" if open_one else rng.choice(["Resolved at scene", "Handed to CID", "No action needed"]),
                                       created_by_username=CREATOR)
            callouts.append(c)
            made += 1
        armed = list(Personnel.objects.filter(service_number__startswith=PREFIX, status="active").order_by("service_number")[:40])
        for j, (kind, rounds, reviewed) in enumerate([("discharge_warning", 2, True), ("discharge_operational", 5, False), ("force_physical", None, False)]):
            who = armed[j * 7]
            f = ForceReport.objects.create(org_unit=who.org_unit, personnel=who, callout=callouts[j], kind=kind, occurred_at=callouts[j].received_at + timedelta(minutes=20),
                                           rounds_fired=rounds, statement="Training example (invented).", created_by_username=CREATOR)
            if reviewed:
                ForceReport.objects.filter(pk=f.pk).update(outcome="within_policy", reviewed_by_username=CREATOR, reviewed_at=now)
            made += 1
        for k in range(8):
            unit = companies[k % len(companies)]
            received = date.today() - timedelta(days=rng.randint(3, 40))
            closed = k < 5
            PublicComplaint.objects.create(
                org_unit=unit, received_on=received, channel=rng.choice(["in_person", "phone", "letter", "sms"]),
                category=rng.choice(["conduct", "force", "property", "delay", "other"]),
                outcome=rng.choice(["substantiated", "not_substantiated", "resolved", "referred", "withdrawn"]) if closed else "",
                closed_on=received + timedelta(days=rng.randint(1, 3)) if closed else None, created_by_username=CREATOR)
            made += 1
    return made


def delete_all():
    from apps.callouts.models import CallOut, ForceReport, PublicComplaint
    from apps.leave.models import RosterShift
    from apps.logistics.models import Asset
    from apps.training.models import PersonQualification
    from apps.weapons.models import WeaponCustody, WeaponDetail
    with transaction.atomic():
        people = Personnel.objects.filter(service_number__startswith=PREFIX)
        ForceReport.objects.filter(created_by_username=CREATOR).delete()
        CallOut.objects.filter(created_by_username=CREATOR).delete()
        PublicComplaint.objects.filter(created_by_username=CREATOR).delete()
        RosterShift.objects.filter(personnel__in=people).delete()
        PersonQualification.objects.filter(personnel__in=people).delete()
        WeaponCustody.objects.filter(asset__identifier__startswith=WEAPON_PREFIX).delete()
        weapons = Asset.objects.filter(identifier__startswith=WEAPON_PREFIX)
        WeaponDetail.objects.filter(asset__in=weapons).delete()
        weapons.delete()
    return names.delete_test_personnel(prefix=PREFIX)


class Command(BaseCommand):
    help = "Add or remove battalion-shaped invented training data (service numbers TRN-0001...). Training copies only."

    def add_arguments(self, parser):
        g = parser.add_mutually_exclusive_group()
        g.add_argument("--people", type=int, help="make sure this many training people exist (max 1000) and refresh the roster")
        g.add_argument("--delete", action="store_true", help="remove everything this command made")
        g.add_argument("--from-env", action="store_true", help="use BIRMAD_TRAINING_DATA (a number adds, 0 removes, unset does nothing)")

    def _add(self, n):
        out = {"people": add_people(n), "roster": refresh_roster(), "weapons": add_weapons(), "qualifications": add_qualifications(), "activity": add_activity()}
        return ", ".join(f"{k} {v}" for k, v in out.items())

    def handle(self, *args, **opts):
        if opts["from_env"]:
            from apps.core import env
            try:  # start-up must never fail because of training data
                raw = env.get("TRAINING_DATA", "").strip()
                if not raw:  # not set: do nothing at all, so a real deployment never runs this
                    return
                n = max(0, min(int(raw), 1000))
                self.stdout.write(f"Training data: {self._add(n)}." if n else f"Training data: {delete_all()} people removed.")
            except Exception as exc:  # noqa: BLE001
                self.stderr.write(f"Training data skipped: {exc}")
            return
        if opts["delete"]:
            self.stdout.write(self.style.SUCCESS(f"Removed training data ({delete_all()} people)."))
        elif opts["people"]:
            if not 1 <= opts["people"] <= 1000:
                raise CommandError("--people must be between 1 and 1000.")
            self.stdout.write(self.style.SUCCESS(f"Training data added: {self._add(opts['people'])}."))
        else:
            raise CommandError("Use --people N, --delete or --from-env.")
