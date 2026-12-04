from django.core.management.base import BaseCommand

from apps.siteadmin import photos


class Command(BaseCommand):
    help = "Download real, freely licensed photos of Egypt (Wikimedia Commons) for every place on the site."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=["commons", "pexels"], default=None,
                            help="where to look (default: Pexels if its API key is saved, otherwise Wikimedia Commons)")
        parser.add_argument("--replace", action="store_true", help="also replace places that already have a photo")

    def handle(self, *args, **o):
        source = o["source"] or ("pexels" if photos._pexels_key() else "commons")
        self.stdout.write(f"Looking for photos on {'Pexels' if source == 'pexels' else 'Wikimedia Commons'}…")
        done, failed = photos.fill(replace=o["replace"], log=self.stdout.write, source=source)
        self.stdout.write(self.style.SUCCESS(f"{done} photo(s) added, {failed} place(s) without a result. "
                                             "Change any of them in Site admin → Appearance → Photos."))
