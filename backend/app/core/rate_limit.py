import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

# Step 5.4 — simple in-memory rate limiter
# { "login:127.0.0.1": deque([time1, time2, ...]) }
# NOTE: lives in THIS server process only. With many servers/workers, use Redis instead.
request_history = defaultdict(deque)


def rate_limit(name: str, max_requests: int, window_seconds: int):
    """Create a dependency that allows `max_requests` per `window_seconds` per IP address."""

    async def check_rate_limit(request: Request):
        client_ip = request.client.host if request.client else "unknown"
        key = f"{name}:{client_ip}"
        now = time.monotonic()
        history = request_history[key]

        # 1. Forget requests that are older than the time window (sliding window)
        while history and now - history[0] > window_seconds:
            history.popleft()

        # 2. Too many requests in the window -> 429
        if len(history) >= max_requests:
            retry_after = int(window_seconds - (now - history[0])) + 1
            print(f"[SECURITY 5.4] BLOCKED {key}: {len(history)}/{max_requests} in {window_seconds}s -> 429 (retry in {retry_after}s)")
            raise HTTPException(
                status_code=429,
                detail=f"Too Many Requests: please wait {retry_after} seconds and try again",
                headers={"Retry-After": str(retry_after)},
            )

        # 3. Allowed -> remember this request
        history.append(now)
        print(f"[SECURITY 5.4] {key}: request {len(history)}/{max_requests} in the last {window_seconds}s")

    return check_rate_limit
