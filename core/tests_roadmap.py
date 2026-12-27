"""Protect the language and layout contracts of shared operator screens."""
from django.template.loader import render_to_string
from django.test import SimpleTestCase
from django.utils.translation import gettext, override

from core.complete_views import BillingForm, InvoiceForm, OrganizationForm
from core.forms import SignupForm


class InterfaceLanguageTests(SimpleTestCase):
    def test_core_labels_follow_the_request_after_module_import(self):
        expected = {
            OrganizationForm: {'name': 'Practice name', 'country': 'Country code',
                               'retention_days': 'Retention period in days'},
            InvoiceForm: {'number': 'Invoice number', 'amount': 'Amount',
                          'currency': 'Currency', 'status': 'Status', 'reference': 'Payment reference'},
            BillingForm: {'plan': 'Plan name', 'expires_at': 'Access until',
                          'practitioner_quota': 'Practitioner quota', 'child_quota': 'Child profile quota',
                          'amount': 'Amount', 'currency': 'Currency', 'status': 'Status',
                          'billing_reference': 'Billing reference'},
            SignupForm: {'email': 'Email'},
        }
        for language in ('fr', 'ar', 'en', 'ar'):
            with self.subTest(language=language), override(language):
                for cls, labels in expected.items():
                    form = cls()
                    for key, source in labels.items():
                        self.assertEqual(str(form[key].label), gettext(source))
                self.assertEqual(str(OrganizationForm()['retention_days'].help_text), gettext(
                    'Choose this policy with your practice adviser before processing erasure.'))

    def test_registration_and_billing_render_in_arabic(self):
        with override('ar'):
            self.assertIn('البريد الإلكتروني', SignupForm()['email'].label_tag())
            self.assertIn('رقم الفاتورة', InvoiceForm()['number'].label_tag())
            self.assertIn('مدة الاحتفاظ بالأيام', OrganizationForm()['retention_days'].label_tag())

    def test_result_labels_are_preserved_at_narrow_widths(self):
        group = dict(target='p', variety='en-us-pilot', exposure_label='A', elicitation_label='B',
                     assistance='إشارة', numerator=6, denominator=9, excluded=2, not_presented=0)
        for language in ('fr', 'ar', 'en'):
            with self.subTest(language=language), override(language):
                html = render_to_string('followup/groups_table.html', {'groups': [group]})
                self.assertEqual(html.count('scope="col"'), 8)
                self.assertEqual(html.count('class="result-label"'), 8)
                self.assertIn('<bdi dir="ltr">6 / 9</bdi>', html)
                self.assertIn('<bdi dir="auto">إشارة</bdi>', html)
                empty = render_to_string('followup/groups_table.html', {'groups': []})
                self.assertIn(gettext('No rated occurrence yet.'), empty)
                no_ratio = render_to_string('followup/groups_table.html',
                                            {'groups': [dict(group, denominator=0)]})
                self.assertIn(gettext('Not calculable'), no_ratio)
                self.assertNotIn('6 / 0', no_ratio)

