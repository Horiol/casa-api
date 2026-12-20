"""casa-api: API de los proyectos personales de casa-pi.

Cada proyecto es un router bajo /api (de momento solo /api/cesta).
Pensada para estar detrás de Tailscale Funnel, escuchando solo en 127.0.0.1.
"""
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__, cesta, config

app = FastAPI(
    title="casa-api",
    version=__version__,
    description="API de los proyectos personales de casa-pi. Todo es de solo lectura.",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["GET"],
                   allow_headers=[], allow_credentials=False, max_age=86400)

_peticiones: dict[str, deque] = defaultdict(deque)


def _ip(request: Request) -> str:
    # Detrás de Funnel la IP real llega en X-Forwarded-For; en local, la del cliente.
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


@app.middleware("http")
async def limitar_y_cachear(request: Request, call_next):
    """Límite sencillo de peticiones por IP y caché corta en las respuestas."""
    ahora = time.monotonic()
    cola = _peticiones[_ip(request)]
    while cola and ahora - cola[0] > 60:
        cola.popleft()
    if len(cola) >= config.LIMITE_POR_MINUTO:
        return JSONResponse({"detail": "Demasiadas peticiones, prueba en un minuto"}, status_code=429,
                            headers={"Retry-After": "60"})
    cola.append(ahora)
    if len(_peticiones) > 10_000:  # que la tabla no crezca sin límite
        for ip in [ip for ip, c in _peticiones.items() if not c or ahora - c[-1] > 60]:
            del _peticiones[ip]
    resp = await call_next(request)
    if request.method == "GET" and resp.status_code == 200 and request.url.path.startswith("/api/cesta"):
        resp.headers["Cache-Control"] = "public, max-age=300"  # los precios cambian una vez al día
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.get("/api/salud", tags=["general"], summary="Comprobar que la API responde")
def salud():
    return {"ok": True, "version": __version__}


app.include_router(cesta.router, prefix="/api")
