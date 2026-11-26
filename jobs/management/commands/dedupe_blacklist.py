"""
Merge blacklist entries for the same person (same phone, email, or name).

    python manage.py dedupe_blacklist          # show what would be merged
    python manage.py dedupe_blacklist --apply  # merge them
"""
from django.core.management.base import BaseCommand

from jobs.blacklist_dedupe import remove_duplicates


class Command(BaseCommand):
    help = "Merge duplicate blacklist entries into the oldest entry for each person."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Actually merge (default is a dry run).")

    def handle(self, *args, apply=False, **kw):
        groups = remove_duplicates(apply=apply)
        if not groups:
            self.stdout.write("No duplicates found.")
            return
        for kept, dups in groups:
            self.stdout.write(f"{kept.name} ({kept.phone or 'no phone'}) <- {len(dups)} duplicate(s) | reason: {kept.reason}")
        n = sum(len(d) for _, d in groups)
        self.stdout.write(self.style.SUCCESS(f"Removed {n} duplicate(s).") if apply
                          else f"{n} duplicate(s) would be removed. Run again with --apply.")
