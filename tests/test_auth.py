"""Unit tests for backend/auth.py password policy, hashing, JWT, and secret handling."""

import os
import unittest
from datetime import timedelta
from unittest.mock import patch

from jose import jwt

from backend import auth


class TestAuthSecurity(unittest.TestCase):
    def test_password_strength_accepts_strong_password(self):
        valid, msg = auth.validate_password_strength("StrongPass1!")
        self.assertTrue(valid, msg)

    def test_password_strength_rejects_weak_passwords(self):
        weak_cases = [
            "Short1!",          # too short
            "alllowercase1!",   # no uppercase
            "ALLUPPERCASE1!",   # no lowercase
            "NoDigitsHere!",    # no digit
            "NoSpecialChar1",   # no special char
            "",                 # empty
        ]
        for pw in weak_cases:
            valid, _ = auth.validate_password_strength(pw)
            self.assertFalse(valid, f"Expected password {pw!r} to be rejected")

    def test_password_hash_and_verify(self):
        hashed = auth.get_password_hash("ValidPass123!")
        self.assertNotEqual(hashed, "ValidPass123!")
        self.assertTrue(auth.verify_password("ValidPass123!", hashed))
        self.assertFalse(auth.verify_password("WrongPass123!", hashed))
        self.assertFalse(auth.verify_password("", hashed))

    def test_jwt_roundtrip_and_subject_normalization(self):
        token = auth.create_access_token({"sub": "User@Example.com"})
        self.assertEqual(auth.decode_access_token(token), "user@example.com")

    def test_jwt_rejects_expired_token(self):
        token = auth.create_access_token(
            {"sub": "user@example.com"},
            expires_delta=timedelta(seconds=-5),
        )
        self.assertIsNone(auth.decode_access_token(token))

    def test_jwt_rejects_invalid_signature_and_missing_subject(self):
        forged = jwt.encode({"sub": "user@example.com"}, "wrong-secret-key", algorithm=auth.ALGORITHM)
        self.assertIsNone(auth.decode_access_token(forged))

        no_sub = auth.create_access_token({"role": "admin"})
        self.assertIsNone(auth.decode_access_token(no_sub))

        no_exp = jwt.encode({"sub": "user@example.com"}, auth.SECRET_KEY, algorithm=auth.ALGORITHM)
        self.assertIsNone(auth.decode_access_token(no_exp))

    def test_production_fails_closed_without_strong_secret(self):
        with patch.dict(os.environ, {"BGAI_ENV": "production", "BGAI_SECRET_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                auth.load_secret_key()

        with patch.dict(
            os.environ,
            {"BGAI_ENV": "production", "BGAI_SECRET_KEY": "CHANGE_THIS_IN_PRODUCTION_1234567890"},
            clear=False,
        ):
            with self.assertRaises(RuntimeError):
                auth.load_secret_key()

        with patch.dict(
            os.environ,
            {"BGAI_ENV": "staging", "BGAI_SECRET_KEY": "too-short"},
            clear=False,
        ):
            with self.assertRaises(RuntimeError):
                auth.load_secret_key()

    def test_production_accepts_strong_secret(self):
        strong = "a" * 64
        with patch.dict(os.environ, {"BGAI_ENV": "production", "BGAI_SECRET_KEY": strong}, clear=False):
            self.assertEqual(auth.load_secret_key(), strong)

    def test_dev_missing_secret_generates_unique_ephemeral_keys(self):
        with patch.dict(os.environ, {"BGAI_ENV": "development", "BGAI_SECRET_KEY": ""}, clear=False):
            key1 = auth.load_secret_key()
            key2 = auth.load_secret_key()
        self.assertGreaterEqual(len(key1), 32)
        self.assertNotEqual(key1, key2)


if __name__ == "__main__":
    unittest.main()
