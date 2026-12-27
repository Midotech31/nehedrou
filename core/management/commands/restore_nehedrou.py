import json
from django.core.management.base import BaseCommand
from core.backups import verify_backup, restore_backup

class Command(BaseCommand):
    help='Verify an encrypted backup or restore into a new isolated database and media directory.'
    def add_arguments(self,parser):
        parser.add_argument('--source',required=True)
        parser.add_argument('--verify-only',action='store_true')
        parser.add_argument('--media-destination')
        parser.add_argument('--sqlite-destination')
        parser.add_argument('--postgres-database')
        parser.add_argument('--portable-local', action='store_true',
                            help='Import a trusted dump containing pg_attver on loopback PostgreSQL only.')
    def handle(self,*args,**options):
        if options['verify_only']:
            if options['portable_local']:
                from django.core.management.base import CommandError
                raise CommandError('Verify the archive separately before a portable import.')
            result=verify_backup(options['source'])
        else:
            from django.core.management.base import CommandError
            if not options['media_destination']:raise CommandError('Provide a fresh private media destination.')
            result=restore_backup(options['source'], options['media_destination'], options['sqlite_destination'],
                                  options['postgres_database'], portable_local=options['portable_local'])
        self.stdout.write(json.dumps(result))
