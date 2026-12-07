"""Validation and deduplication checks without external dependencies."""
import unittest
from decimal import Decimal
from app.services.csv_validation import _parse_linha, _ler_valor

class CsvValidationTests(unittest.TestCase):
    def row(self, **overrides):
        data = dict(data='2026-10-01', descricao='Mercado', valor='120.50', tipo='despesa', categoria='Alimentacao')
        data.update(overrides)
        return data

    def test_equivalent_rows_have_identical_fingerprint(self):
        _, first = _parse_linha(self.row())
        data, second = _parse_linha(self.row(descricao='  MERCADO  ', valor='120,50', categoria='alimentacao'))
        self.assertEqual(first, second)
        self.assertEqual(data['valor'], Decimal('120.50'))

    def test_distinct_business_fields_change_fingerprint(self):
        _, first = _parse_linha(self.row())
        for changes in [dict(data='2026-10-02'), dict(valor='121'), dict(tipo='receita'), dict(categoria='Outra'), dict(descricao='Outro')]:
            self.assertNotEqual(first, _parse_linha(self.row(**changes))[1])

    def test_currency_formats(self):
        for text in ['1.234,56', '1,234.56', 'R$ 1234,56']:
            self.assertEqual(_ler_valor(text), Decimal('1234.56'))

    def test_invalid_values(self):
        for text in ['', 'NaN', 'Infinity', '-1', '0', '0.001', '10000000000', 'abc']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                _ler_valor(text)

    def test_invalid_rows(self):
        for changes in [dict(data='2026-02-30'), dict(tipo='invalido'), dict(descricao=''), dict(descricao='x'*181), dict(categoria=' '), dict(categoria='x'*81)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                _parse_linha(self.row(**changes))
