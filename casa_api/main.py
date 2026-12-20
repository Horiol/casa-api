"""casa-api: API for the personal projects running on casa-pi.

Each project is a router under /api (for now only /api/basket).
Meant to run behind Tailscale Funnel, listening on 127.0.0.1 only.
"""
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__, basket, config

app = FastAPI(
    title="casa-api",
    version=__version__,
    description="API for the personal projects running on casa-pi. Everything is read-only.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["GET"],
                   allow_headers=[], allow_credentials=False, max_age=86400)

_requests: dict[str, deque] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    # Behind Funnel the real client IP arrives in X-Forwarded-For; locally, use the peer address.
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


@app.middleware("http")
async def rate_limit_and_cache(request: Request, call_next):
    """Simple per-IP rate limit plus short caching of responses."""
    now = time.monotonic()
    window = _requests[_client_ip(request)]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= config.RATE_LIMIT_PER_MINUTE:
        return JSONResponse({"detail": "Too many requests, try again in a minute"}, status_code=429,
                            headers={"Retry-After": "60"})
    window.append(now)
    if len(_requests) > 10_000:  # keep the table bounded
        for ip in [ip for ip, w in _requests.items() if not w or now - w[-1] > 60]:
            del _requests[ip]
    resp = await call_next(request)
    if request.method == "GET" and resp.status_code == 200 and request.url.path.startswith("/api/basket"):
        resp.headers["Cache-Control"] = "public, max-age=300"  # prices change once a day
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.get("/api/healthz", tags=["general"], summary="Liveness check")
def healthz():
    return {"status": "ok", "version": __version__}


app.include_router(basket.router, prefix="/api")
