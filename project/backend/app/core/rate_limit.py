import time
from fastapi import Request, HTTPException, status

# Estructuras simples en memoria: {key: [timestamps]}
AUTH_BUCKET: dict[str, list[float]] = {}
API_BUCKET: dict[str, list[float]] = {}

WINDOW_SECONDS = 60.0

# Última limpieza de cada bucket (id del dict -> instante monotónico)
_LAST_SWEEP: dict[int, float] = {}


def _sweep(bucket: dict, now: float) -> None:
    """Drop the keys whose requests are all outside the window (at most once per window).

    Without this every IP that ever called login or register stayed in memory for the life
    of the process: the bucket grew with each new client and was never freed.
    """
    last = _LAST_SWEEP.get(id(bucket))
    if last is not None and now - last < WINDOW_SECONDS:
        return
    _LAST_SWEEP[id(bucket)] = now
    for key in [k for k, arr in bucket.items() if not arr or now - arr[-1] >= WINDOW_SECONDS]:
        del bucket[key]


def _allow(bucket: dict, key: str, per_minute: int):
    # Monotonic clock: with time.time() an NTP step backwards left the old timestamps "in the
    # future", so they never left the window and the client stayed blocked for that long
    now = time.monotonic()
    _sweep(bucket, now)
    arr = [t for t in bucket.get(key, []) if now - t < WINDOW_SECONDS]

    if len(arr) >= per_minute:
        # Time until the oldest request leaves the window (a limit of 0 has no requests: the
        # whole window; min() of the empty list was a 500 on every request)
        retry_after = int(WINDOW_SECONDS - (now - min(arr))) + 1 if arr else int(WINDOW_SECONDS)
        if arr:
            bucket[key] = arr
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many requests. Please try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)}
        )

    arr.append(now)
    bucket[key] = arr

async def rate_limit_auth(request: Request, per_minute: int):
    ip = request.client.host if request.client else "unknown"
    _allow(AUTH_BUCKET, ip, per_minute)

async def rate_limit_api(request: Request, per_minute: int, token_sub: str | None = None):
    key = token_sub or (request.client.host if request.client else "unknown")
    _allow(API_BUCKET, key, per_minute)
