from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from ads.models import Ad


class Command(BaseCommand):
    help = "Permanently delete ads (and their photo files) that expired long ago."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int,
                            default=settings.EXPIRED_AD_RETENTION_DAYS,
                            help="delete ads that expired more than this many days ago")
        parser.add_argument("--dry-run", action="store_true",
                            help="only show what would be deleted")

    def handle(self, *args, **options):
        if options["days"] < 7:
            raise CommandError("--days must be at least 7, so people can renew.")
        cutoff = timezone.now() - timedelta(days=options["days"])
        dry = options["dry_run"]

        ads_count = photos_count = freed = 0
        for ad in Ad.objects.filter(expires__lt=cutoff).prefetch_related("photos"):
            for photo in ad.photos.all():
                for stored in (photo.image, photo.thumb):
                    if stored:
                        try:
                            freed += stored.size
                        except OSError:
                            pass
                photos_count += 1
                if not dry:
                    photo.delete()      # removes both files from the disk
            ads_count += 1
            if not dry:
                ad.delete()

        verb = "Would delete" if dry else "Deleted"
        self.stdout.write(
            f"{verb} {ads_count} ads and {photos_count} photos, "
            f"about {freed / 1024 / 1024:.1f} MB.")