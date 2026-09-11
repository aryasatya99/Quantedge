"""
Fake Client: FakeRedisClient

Implementasi in-memory dari subset Redis client (get/set/delete dengan
TTL) yang dipakai use case password reset, untuk testing tanpa Redis
sungguhan. Menyediakan `expire_now` untuk mensimulasikan key yang sudah
kedaluwarsa/dihapus otomatis oleh Redis (TTL habis) -- state akhirnya
identik dengan "key tidak pernah ada", persis seperti perilaku Redis asli.

Juga mendukung `register_script`/`ttl` (dipakai RedisRateLimiter, P1-3)
-- implementasi in-memory INCR+EXPIRE-bersyarat ini cukup untuk unit
test SEKUENSIAL (memverifikasi limit tercapai, window mereset, key
berbeda tidak saling memengaruhi). Test race condition/atomicity
SUNGGUHAN terhadap Redis asli ada di
tests/integration/test_rate_limit_concurrency.py -- fake ini TIDAK
mereproduksi atomicity nyata (tidak ada I/O yang bisa diinterleave),
persis seperti FakeHoldingRepository di P1-2.
"""


class _FakeIncrExpireScript:
    """Meniru AsyncScript dari redis.asyncio.Redis.register_script()."""

    def __init__(self, storage: dict[str, str], ttls: dict[str, int]) -> None:
        self._storage = storage
        self._ttls = ttls

    async def __call__(self, keys: list[str], args: list) -> int:
        key = keys[0]
        window_seconds = int(args[0])
        current = int(self._storage.get(key, "0")) + 1
        self._storage[key] = str(current)
        if current == 1:
            self._ttls[key] = window_seconds
        return current


class FakeRedisClient:
    """Implementasi in-memory sederhana dari Redis client, khusus testing."""

    def __init__(self) -> None:
        self._storage: dict[str, str] = {}
        self._ttls: dict[str, int] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._storage[key] = value
        if ex is not None:
            self._ttls[key] = ex

    async def get(self, key: str) -> str | None:
        return self._storage.get(key)

    async def delete(self, key: str) -> None:
        self._storage.pop(key, None)
        self._ttls.pop(key, None)

    async def ttl(self, key: str) -> int:
        """-2 kalau key tidak ada, meniru konvensi Redis asli."""
        return self._ttls.get(key, -2)

    def register_script(self, script_body: str) -> _FakeIncrExpireScript:
        return _FakeIncrExpireScript(self._storage, self._ttls)

    def expire_now(self, key: str) -> None:
        """Simulasikan Redis mengeluarkan key ini karena TTL sudah habis."""
        self._storage.pop(key, None)
        self._ttls.pop(key, None)
