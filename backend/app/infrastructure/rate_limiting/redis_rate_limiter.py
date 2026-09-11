"""
Infrastructure: RedisRateLimiter

Fixed-window rate limiter berbasis Redis, dipakai untuk melindungi
endpoint authentication dari brute-force/credential-stuffing/abuse.

Kenapa Lua script, bukan INCR lalu EXPIRE terpisah? Karena dua perintah
terpisah membuka celah race: kalau proses crash (atau di-preempt) tepat
di antara INCR dan EXPIRE, key tersebut kehilangan TTL-nya dan menjadi
permanent lockout untuk key itu -- ironisnya, bug rate-limiter sendiri
jadi bisa dieksploitasi untuk DoS user yang sah. Lua script dieksekusi
Redis secara ATOMIK (single-threaded, tidak ada request lain yang bisa
"menyelip" di tengah), jadi INCR+EXPIRE-bersyarat SELALU tuntas sebagai
satu unit -- kelas bug yang sama persis dengan lost-update yang
diperbaiki di P1-2, hanya di domain rate limiting, bukan portfolio.

Ini juga membuat rate limiter otomatis aman dipakai lintas banyak
worker Uvicorn / banyak container backend sekaligus: state counter
hidup di Redis (satu sumber kebenaran bersama), bukan di memory proses
Python manapun.
"""

import logging

import redis.asyncio as redis

logger = logging.getLogger(__name__)

# KEYS[1] = key counter, ARGV[1] = window (detik).
# Hanya set TTL saat INCR pertama kali membuat key (current == 1) --
# request berikutnya dalam window yang sama TIDAK mereset countdown TTL,
# supaya window benar-benar "fixed" dari percobaan pertama, bukan
# "sliding" yang bisa membuat lockout tidak pernah berakhir kalau
# attacker terus mencoba tepat sebelum TTL habis.
_INCR_AND_EXPIRE_IF_FIRST = """
local current = redis.call("INCR", KEYS[1])
if tonumber(current) == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end
return current
"""


class RateLimitResult:
    """Hasil satu pengecekan rate limit."""

    def __init__(self, allowed: bool, current_count: int, retry_after_seconds: int) -> None:
        self.allowed = allowed
        self.current_count = current_count
        self.retry_after_seconds = retry_after_seconds


class RedisRateLimiter:
    """Fixed-window counter rate limiter, atomik lewat Lua script Redis."""

    def __init__(self, redis_client: redis.Redis) -> None:
        self._redis = redis_client
        self._script = redis_client.register_script(_INCR_AND_EXPIRE_IF_FIRST)

    async def hit(self, key: str, window_seconds: int, max_attempts: int) -> RateLimitResult:
        """
        Mencatat satu percobaan untuk `key` dalam window saat ini, lalu
        mengembalikan apakah masih di bawah limit.

        FAIL-OPEN kalau Redis tidak reachable: request tetap diizinkan
        (bukan ditolak) -- lihat docstring modul rate_limit_dependencies
        untuk penjelasan lengkap trade-off ini. Kegagalan dicatat sebagai
        warning log, tidak disembunyikan diam-diam.
        """
        try:
            current = await self._script(keys=[key], args=[window_seconds])
        except redis.RedisError:
            logger.warning(
                "Rate limiter: Redis tidak reachable untuk key=%s -- fail-open, request diizinkan",
                key,
            )
            return RateLimitResult(allowed=True, current_count=0, retry_after_seconds=0)

        current = int(current)
        if current > max_attempts:
            ttl = await self._redis.ttl(key)
            retry_after = ttl if ttl and ttl > 0 else window_seconds
            return RateLimitResult(
                allowed=False, current_count=current, retry_after_seconds=retry_after
            )

        return RateLimitResult(allowed=True, current_count=current, retry_after_seconds=0)
