# redis_util.py – helper for atomic once‑time token consumption

"""
Utility functions that wrap Redis operations required for the
one‑time download token implementation.

* ``atomic_use_token(token: str, ttl: int) -> bool``
  Executes a Lua script that – in a single Redis command –
  checks whether the ``used_token:<token>`` key exists and, if not,
  creates it with the supplied TTL.  The function returns ``True`` when
  the token was successfully marked as used (i.e. this request is the
  first one), otherwise ``False``.

The function deliberately raises any ``redis.exceptions.ConnectionError``
so that the calling view can translate the failure into a HTTP 503
(Service Unavailable) response.
"""

from django.core.cache import caches
import redis

# Lua script for atomic check‑and‑set of the used‑token flag.
# KEYS[1] – the used‑token key (e.g. "used_token:<token>")
# ARGV[1] – TTL in seconds (how long the flag should live)
_LUA_ATOMIC_USE = """
local used = redis.call('GET', KEYS[1])
if used then
    return 0
end
redis.call('SET', KEYS[1], '1', 'EX', ARGV[1])
return 1
"""

def atomic_use_token(token: str, ttl: int) -> bool:
    """Mark *token* as used atomically.

    Returns ``True`` if the token was not previously used and the flag
    was set successfully; ``False`` if the flag already existed.
    ``redis.exceptions.ConnectionError`` (or other ``redis`` errors) are
    allowed to propagate so the caller can treat the situation as a
    Redis outage.
    """
    client = caches["default"].client.get_client()  # type: ignore[arg-type]
    used_key = f"used_token:{token}"
    try:
        result = client.eval(_LUA_ATOMIC_USE, 1, used_key, ttl)
        return bool(result)
    except redis.exceptions.ConnectionError:
        # Propagate – view will convert to 503.
        raise
    except Exception as exc:
        # Unexpected Redis error – re‑raise to be handled upstream.
        raise exc

