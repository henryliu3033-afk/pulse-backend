"""
以 Redis 實作固定視窗 (fixed-window) 限流。

設計：用 INCR 對 key 計數，第一次計數時設定 TTL（window 秒）；
window 內超過 limit 次即擋下。Redis 不可用時放行（best-effort），
限流是保護機制、不該因快取層故障而讓正常使用者無法登入。
"""
import cache


def allow(key: str, limit: int, window: int) -> bool:
    """window 秒內允許最多 limit 次；超過回 False。"""
    client = cache._client
    if not client:
        return True
    try:
        current = client.incr(key)
        if current == 1:
            client.expire(key, window)
        return current <= limit
    except Exception:
        return True
