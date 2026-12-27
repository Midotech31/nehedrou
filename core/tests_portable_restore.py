from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from core.portable_restore import adapt_schema, prepare_import, validate_destination

HOST = '127.0.0.1'
CONFIG = {'NAME':'active', 'HOST':HOST, 'PORT':5432, 'USER':'operator'}
ATTRIBUTE = b"ALTER TABLE ONLY public.core_x ALTER COLUMN col SET (pg_attver=542);\r\n"


class PortableRestoreTests(SimpleTestCase):
    def test_column_only(self):
        pre = b"CREATE TABLE public.core_x (col text);\n"
        self.assertEqual(adapt_schema(pre + ATTRIBUTE + ATTRIBUTE), (pre+b'\n\n', 2))

    def test_no_guessing_or_data_rewrite(self):
        for unexpected in (b'', b"SELECT 'pg_attver';\n", b"COPY data FROM stdin;\n"+ATTRIBUTE,
                           ATTRIBUTE+b"SET pg_attver=1;", ATTRIBUTE.replace(b'public.',b'other.')):
            with self.subTest(unexpected=unexpected), self.assertRaises(CommandError):
                adapt_schema(unexpected)

    def test_local_only(self):
        for config, host, db in ((CONFIG,'other','copy'), (CONFIG,HOST,'active'),
                ({**CONFIG,'HOST':'elsewhere'},HOST,'copy'), (CONFIG,HOST,'not a name')):
            with self.assertRaises(CommandError):
                validate_destination(config,host,db)

    def test_verify_does_not_convert(self):
        with self.assertRaisesMessage(CommandError, "separately"):
            call_command('restore_nehedrou',source='sample.enc',verify_only=True,portable_local=True)

    @patch('core.portable_restore._binary', side_effect=lambda name: name)
    def test_exact_data_and_atomic_import(self, binary):
        data = b"COPY public.core_x FROM stdin;\n"+ATTRIBUTE+b"\\.\n"
        def runner(args, env, **kwargs):
            self.assertNotIn('NEHEDROU_BACKUP_KEY', env)
            if args[0]=='pg_restore':
                self.assertNotIn('PGPASSWORD',env)
                kwargs['stdout'].write({'--section=pre-data':ATTRIBUTE,'--section=data':data,
                                        '--section=post-data':b'SELECT 1;'}[args[1]])
            else:
                self.assertIn('--set=ON_ERROR_STOP=1',args)
                self.assertIn('--single-transaction',args)
                self.assertEqual(kwargs['stdin'].read(),b'\n\n'+data+b'\nSELECT 1;\n')
        with TemporaryDirectory() as folder, patch('core.portable_restore._run',side_effect=runner) as run:
            execute, count = prepare_import(Path(folder)/'dump.bin',CONFIG,HOST,'copy')
            self.assertEqual(count,1)
            self.assertEqual(run.call_count,3)
            execute()
            self.assertEqual(run.call_count,4)

    @patch('core.portable_restore._binary',side_effect=lambda name:name)
    def test_stop_before_database_on_post_schema_mismatch(self, binary):
        def runner(args,env,stdout):
            self.assertEqual(args[0],'pg_restore')
            stdout.write(ATTRIBUTE)
        with TemporaryDirectory() as folder, patch('core.portable_restore._run',side_effect=runner):
            with self.assertRaisesMessage(CommandError,'Unexpected metadata'):
                prepare_import(Path(folder)/'dump.bin',CONFIG,HOST,'copy')
