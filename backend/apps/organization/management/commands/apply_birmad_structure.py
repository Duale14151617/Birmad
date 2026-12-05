from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.audit.services import record
from apps.organization import birmad_structure
from apps.organization.models import OrganizationalUnit, ServiceBranch, UnitType


class Command(BaseCommand):
    help = ("Apply the Birmad Force structure: the Birmad battalion command with its operations and personnel staff, and N companies (Urur), "
            "each with four headquarters offices, two platoons (Horin) with three offices and three squads (Koox) each, and two units (Unug) per "
            "squad. Birmad only. Dry run by default; pass --apply to write. Idempotent and additive.")

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Write the changes (default is a dry run).")
        parser.add_argument("--companies", type=int, default=birmad_structure.DEFAULT_COMPANIES,
                            help="Number of companies (Urur). Raise it later to add more; nothing is ever removed.")

    def handle(self, *args, **opts):
        apply = opts["apply"]
        if not 1 <= opts["companies"] <= birmad_structure.MAX_COMPANIES:
            raise CommandError(f"--companies must be between 1 and {birmad_structure.MAX_COMPANIES}.")
        with transaction.atomic():
            lines = birmad_structure.apply(OrganizationalUnit, UnitType, ServiceBranch, dry_run=not apply, companies=opts["companies"])
            if apply and any(a != "blocked" for a, _ in lines):
                record("org.birmad_structure_applied", entity_type="organization",
                       metadata={"actions": [f"{a}: {d}" for a, d in lines][:50], "count": len(lines)})
        for action, detail in lines:
            self.stdout.write(f"{'APPLIED' if apply and action != 'blocked' else 'WOULD' if not apply else 'NOTE'} {action}: {detail}")
        if not lines:
            self.stdout.write("Birmad structure already matches. Nothing to do.")
        elif not apply:
            self.stdout.write(self.style.WARNING("Dry run only. Re-run with --apply to write these changes."))
