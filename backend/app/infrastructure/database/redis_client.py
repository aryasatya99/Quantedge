"""
Redis Client

Menyediakan koneksi Redis untuk menyimpan refresh token yang aktif.
Key disusun sebagai 'refresh_token:{jti}' dengan value berupa user_id,
dan TTL otomatis sesuai masa berlaku refresh token (diatur saat SET,
bukan dihitung manual) - Redis akan otomatis menghapus key ini saat
kedaluwarsa, sehingga tidak perlu proses cleanup terpisah.
"""

import redis.asyncio as redis

from app.core.config import get_settings

settings = get_settings()

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)


async def get_redis_client() -> redis.Redis:
    """Dependency FastAPI untuk menyediakan Redis client."""
    return redis_client
