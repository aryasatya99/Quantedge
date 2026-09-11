"""
Password Hasher Service (Argon2)

Service ini adalah satu-satunya tempat di seluruh aplikasi yang tahu
algoritma hashing password yang dipakai. Use case di application layer
akan bergantung pada class ini lewat dependency injection, tapi domain
layer TIDAK PERNAH tahu soal Argon2 sama sekali.

Argon2 dipilih (bukan bcrypt) karena merupakan pemenang Password
Hashing Competition 2015, lebih resisten terhadap serangan GPU/ASIC
dibanding bcrypt yang lebih tua.
"""

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import VerifyMismatchError


class PasswordHasher:
    """Wrapper untuk hashing dan verifikasi password menggunakan Argon2."""

    def __init__(self) -> None:
        self._hasher = Argon2Hasher()

    def hash(self, plain_password: str) -> str:
        """Mengubah password mentah menjadi hash yang aman disimpan."""
        return self._hasher.hash(plain_password)

    def verify(self, plain_password: str, hashed_password: str) -> bool:
        """
        Memverifikasi apakah password mentah cocok dengan hash yang tersimpan.

        Mengembalikan False (bukan melempar exception) jika tidak cocok,
        supaya use case di application layer bisa menangani ini dengan
        alur kontrol normal (if/else), bukan try/except untuk kasus yang
        sebenarnya adalah alur bisnis biasa (password salah itu wajar
        terjadi, bukan kondisi error tak terduga).
        """
        try:
            return self._hasher.verify(hashed_password, plain_password)
        except VerifyMismatchError:
            return False
