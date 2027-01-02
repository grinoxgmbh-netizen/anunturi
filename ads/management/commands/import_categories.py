from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from ads.models import Category


class Command(BaseCommand):
    help = "Create or update categories from an indented text file."

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--dry-run", action="store_true",
                            help="show what would happen, save nothing")

    def handle(self, *args, **options):
        path = Path(options["file"])
        if not path.exists():
            raise CommandError(f"File not found: {path}")

        rows, prev = [], -1
        for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            if "\t" in raw:
                raise CommandError(f"Line {n}: use spaces, not tabs.")
            indent = len(raw) - len(raw.lstrip(" "))
            if indent % 2:
                raise CommandError(f"Line {n}: indent with 2 spaces per level.")
            level = indent // 2
            if level > 2:
                raise CommandError(f"Line {n}: at most 3 levels (category, group, item).")
            if level > prev + 1:
                raise CommandError(f"Line {n}: indented too deep for the line above.")
            parts = [p.strip() for p in raw.split("|")] + ["", "", "", ""]
            if not parts[0]:
                raise CommandError(f"Line {n}: the Romanian name is missing.")
            rows.append((n, level, parts[0], parts[1], parts[2], parts[3]))
            prev = level

        created = updated = 0
        seen, parents, counters = set(), {}, {}

        with transaction.atomic():
            for n, level, ro, ru, en, icon in rows:
                parent = parents.get(level - 1) if level else None
                if parent is not None and parent.ad_set.exists():
                    raise CommandError(
                        f"Line {n}: '{parent.name}' already has ads, so it cannot get "
                        "sub-categories. Move its ads to another category first.")

                key = parent.pk if parent else 0
                counters[key] = counters.get(key, 0) + 10

                cat = Category.objects.filter(parent=parent, name=ro).first()
                if cat is None:
                    cat = Category(parent=parent, name=ro, slug=self.make_slug(ro, parent))
                    created += 1
                else:
                    updated += 1
                cat.name_ru, cat.name_en = ru, en
                cat.position = counters[key]
                if level == 0 and icon:
                    cat.icon = icon
                cat.save()
                parents[level] = cat
                seen.add(cat.pk)

            if options["dry_run"]:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            f"{'Dry run (nothing saved): ' if options['dry_run'] else ''}"
            f"{created} created, {updated} already existed and were updated."))

        leftovers = [c for c in Category.objects.all() if c.pk not in seen]
        if leftovers and not options["dry_run"]:
            self.stdout.write("Not in the file (left untouched):")
            for c in leftovers:
                self.stdout.write(f"  {c.path}  [{c.ad_set.count()} ads]")

    def make_slug(self, name, parent):
        base = slugify(name) or "category"
        if Category.objects.filter(slug=base).exists() and parent is not None:
            base = slugify(f"{parent.slug}-{name}")
        slug, i = base, 2
        while Category.objects.filter(slug=slug).exists():
            slug = f"{base}-{i}"
            i += 1
        return slug