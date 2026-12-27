import time
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse

# Estructuras simples en memoria: {key: [timestamps]}
AUTH_BUCKET: dict[str, list[float]] = {}
API_BUCKET: dict[str, list[float]] = {}
# Última purga de cada estructura (por id): sin ella cada IP o usuario visto dejaba su entrada para siempre
_LAST_PURGE: dict[int, float] = {}

def _purge_expired(bucket: dict, now: float, window: float):
    """Descarta, como mucho una vez por ventana, las claves sin peticiones dentro de la ventana."""
    # Una última purga «en el futuro» (time.time() retrocedió o el id es de otra estructura ya
    # liberada) no cuenta: si no, no se purgaría nada hasta que el reloj la alcanzara
    if 0 <= now - _LAST_PURGE.get(id(bucket), float("-inf")) < window:
        return
    _LAST_PURGE[id(bucket)] = now
    for key in [k for k, arr in bucket.items() if not arr or now - arr[-1] >= window]:
        del bucket[key]

def _allow(bucket: dict, key: str, per_minute: int):
    now = time.time()
    window = 60.0
    _purge_expired(bucket, now, window)
    arr = bucket.get(key, [])
    arr = [t for t in arr if now - t < window]
    
    if len(arr) >= per_minute:
        # Calculate time until oldest request expires
        oldest_request = min(arr)
        retry_after = int(window - (now - oldest_request)) + 1
        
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