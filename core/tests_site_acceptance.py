import json
import uuid
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from core.ops_readiness import operations_report, private_storage_configured, canonical_https_origin
from catalog.models import Activity, Variety


@override_settings(DEMO_EPHEMERAL=False, MEDIA_STORAGE_DURABLE=True, MEDIA_STORAGE_BACKEND='filesystem')
class IndependentHostTests(SimpleTestCase):
    def test_independent_directory(self):
        with TemporaryDirectory() as d, override_settings(MEDIA_ROOT=d):
            with self.settings(BASE_DIR=Path(d)/'code',STATIC_ROOT=Path(d)/'assets'):
                self.assertFalse(private_storage_configured())
            self.assertTrue(operations_report()['configuration']['private_durable_media_configured'])
            with self.settings(DEMO_EPHEMERAL=True):
                self.assertFalse(private_storage_configured())
            with self.settings(MEDIA_STORAGE_DURABLE=False):
                self.assertFalse(private_storage_configured())
            with self.settings(STATICFILES_DIRS=[d]):
                self.assertFalse(private_storage_configured())
        with self.settings(MEDIA_ROOT=d):
            self.assertFalse(private_storage_configured())

    def test_remote_storage_does_not_require_a_local_directory(self):
        with self.settings(MEDIA_STORAGE_BACKEND='s3', MEDIA_ROOT=''):
            self.assertTrue(private_storage_configured())

    def test_origin_diagnostics(self):
        for url in ('https://example.test','https://example.test:8443/'):
            self.assertTrue(canonical_https_origin(url))
        for url in ('http://example.test','https://example.test/other','https://example.test/?q=1',
                    'https://example.test/#fragment','https://example.test:99999','https://example.test:'):
            self.assertFalse(canonical_https_origin(url))


class QualificationTests(TestCase):
    def test_logo_uses_the_visible_bilingual_name(self):
        for lang in ('ar','fr','en'):
            response = self.client.get(f'/{lang}/')
            self.assertContains(response, 'aria-labelledby="brand-name"',count=1)
            self.assertContains(response, 'id="brand-name"',count=1)

    @override_settings(OFFERED_CONTENT_VARIETIES=('ar-dz-pilot',))
    def test_worklist_is_minimal_and_only_tracks_latest_real_version(self):
        code='ar-dz-pilot'
        variety=Variety.objects.create(code=code,language='ar',label='Fictional')
        values=dict(variety=variety,series=uuid.uuid4(),title='Fictional private title',
                    contrast='fictional',word_a='fictif-a',word_b='fictif-b',
                    instructions={'fr':'Fictif','ar':'مثال','en':'Fictional'},
                    population='Fictional software fixture',rights='Fictional rights only')
        Activity.objects.create(**values,is_demo=False,version=1,state='draft')
        Activity.objects.create(**values,is_demo=False,version=2,state='review',
                                audio_a='https://fictional.example/fr/media/00000000-0000-0000-0000-000000000001')
        Activity.objects.create(**{**values,'series':uuid.uuid4()},is_demo=True,state='draft')
        output=StringIO()
        with self.assertNumQueries(1):
            call_command('review_queue',stdout=output)
        raw=output.getvalue()
        for hidden in ('Fictional','fictif-a','https://'):
            self.assertNotIn(hidden,raw)
        report=json.loads(raw)
        self.assertEqual(report['by_variety'][code],dict(series=1,missing_audio_slots=1,missing_image_slots=2))
        self.assertEqual(report['rows'],[dict(variety=code,series=str(values['series']),version=2,state='review',
                                              missing_audio=['B'],missing_image=['A','B'])])
