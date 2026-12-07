"""Dependency-free password checks: python -m unittest discover -s checks -v."""
import unittest
from app.security import hash_password, verify_password, token_digest

class SecurityTests(unittest.TestCase):
    def test_hash_is_salted_and_verifiable(self):
        first = hash_password('example-password-123')
        second = hash_password('example-password-123')
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password('example-password-123', first))
        self.assertFalse(verify_password('wrong-password', first))

    def test_invalid_hash_is_rejected(self):
        for encoded in ['', 'invalid', 'other$abcd$abcd', 'scrypt$not-hex$abc']:
            self.assertFalse(verify_password('password', encoded))

    def test_token_digest_is_stable_and_does_not_store_raw_token(self):
        self.assertEqual(token_digest('test-token'), token_digest('test-token'))
        self.assertEqual(len(token_digest('test-token')), 64)
        self.assertNotEqual(token_digest('test-token'), token_digest('another-token'))
