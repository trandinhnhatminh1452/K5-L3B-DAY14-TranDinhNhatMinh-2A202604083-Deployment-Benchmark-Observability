"""
Rate limiting (tiêu chí 7).

Yêu cầu:
  • Mỗi API key tối đa RATE_LIMIT_PER_MINUTE request trong 60 giây (sliding window)
  • Vượt giới hạn → HTTP 429, kèm header Retry-After
  • State lưu trong Redis để mọi worker / instance dùng chung và vẫn còn sau khi
    restart agent (script chấm sẽ restart agent để kiểm tra)
"""
import time
from fastapi import HTTPException
from app.config import settings
from app.redis_client import get_redis_client


def check_rate_limit(key: str) -> None:
    client = get_redis_client()
    limit = settings.rate_limit_per_minute
    window = 60
    now = time.time()
    redis_key = f"rate_limit:{key}"

    if client:
        try:
            pipe = client.pipeline()
            # Xóa các request cũ ngoài cửa sổ 60s
            pipe.zremrangebyscore(redis_key, 0, now - window)
            # Đếm số request hiện có trong cửa sổ
            pipe.zcard(redis_key)
            # Lấy request cũ nhất còn trong cửa sổ để tính retry_after
            pipe.zrange(redis_key, 0, 0, withscores=True)
            results = pipe.execute()

            current_count = results[1]
            oldest_entries = results[2]

            if current_count >= limit:
                oldest_time = oldest_entries[0][1] if oldest_entries else now
                retry_after = max(1, int(oldest_time + window - now) + 1)
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded",
                    headers={"Retry-After": str(retry_after)},
                )

            # Thêm request hiện tại
            pipe = client.pipeline()
            pipe.zadd(redis_key, {str(now): now})
            pipe.expire(redis_key, window + 5)
            pipe.execute()
            return
        except HTTPException:
            raise
        except Exception:
            pass
