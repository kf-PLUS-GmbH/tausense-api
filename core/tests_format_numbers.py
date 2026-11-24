from django.test import SimpleTestCase

from core.format_numbers import format_de_decimal, format_de_int


class FormatNumbersTests(SimpleTestCase):
    def test_de_int(self):
        self.assertEqual(format_de_int(1234567), '1.234.567')
        self.assertEqual(format_de_int(42), '42')
        self.assertEqual(format_de_int(-1200), '-1.200')

    def test_de_decimal(self):
        self.assertEqual(format_de_decimal(1234.5, 1), '1.234,5')
        self.assertEqual(format_de_decimal(0.08, 2), '0,08')