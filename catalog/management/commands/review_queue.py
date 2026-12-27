import json
from django.core.management.base import BaseCommand
from catalog.review_workload import review_queue
from core.management.commands.check_readiness import offered_content_varieties


class Command(BaseCommand):
    help = 'List missing A/B references by variety, series and latest version without content or user data.'

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(review_queue(offered_content_varieties()), indent=2))
