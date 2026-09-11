"""
Unit Tests: PasswordHasher (Argon2)
"""

from app.infrastructure.security.password_hasher import PasswordHasher


class TestPasswordHasher:
    def test_verify_succeeds_for_correct_password(self):
        hasher = PasswordHasher()
        hashed = hasher.hash("correct-horse-battery-staple")

        assert hasher.verify("correct-horse-battery-staple", hashed) is True

    def test_verify_fails_for_wrong_password(self):
        hasher = PasswordHasher()
        hashed = hasher.hash("correct-horse-battery-staple")

        assert hasher.verify("wrong-password", hashed) is False

    def test_hash_does_not_store_plaintext(self):
        hasher = PasswordHasher()
        plain = "correct-horse-battery-staple"

        assert hasher.hash(plain) != plain

    def test_hash_is_salted_and_differs_between_calls(self):
        hasher = PasswordHasher()
        plain = "correct-horse-battery-staple"

        assert hasher.hash(plain) != hasher.hash(plain)
