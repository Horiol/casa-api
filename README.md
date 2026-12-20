# casa-api

API de mis proyectos personales. Corre en una Raspberry Pi de casa (`casa-pi`) con FastAPI y se publica en Internet con Tailscale Funnel.

Cada proyecto es un router bajo `/api`. **Todo es de solo lectura.**

| Ruta | Qué devuelve |
|---|---|
| `GET /api/salud` | `{"ok": true, "version": …}` |
| `GET /api/cesta/resumen` | Total de la cesta de la compra por día |
| `GET /api/cesta/productos` | Productos con su último precio (`?historial=true` para todos los precios, `&desde=AAAA-MM-DD`) |
| `GET /api/cesta/productos/{clave}` | Un producto con su historial (`?desde=…`) |
| `/api/docs` | Documentación interactiva (Swagger) |

## La cesta

Una tarea diaria de la Pi (fuera de este repo) lee los precios de una lista de productos en la web pública de bonÀrea y los guarda en SQLite. La API solo **lee** esa base de datos (`mode=ro`).

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
CASA_API_CESTA_DB=/ruta/a/super.db .venv/bin/uvicorn casa_api.main:app --reload
```

Configuración por variables de entorno (ver `casa_api/config.py` y `deploy/casa-api.env.example`).

## Seguridad

- Solo métodos `GET`, sin cookies ni credenciales. CORS abierto para que cualquier web estática pueda consultarla.
- Límite de peticiones por IP (60/min por defecto).
- En la Pi:
  - Escucha solo en `127.0.0.1`. Desde fuera se llega únicamente por Tailscale Funnel, que solo expone `/api`.
  - Corre con un usuario propio sin permisos y con el aislamiento de systemd de `deploy/casa-api.service`: no puede escribir en el disco ni ganar privilegios.
- Sin secretos en el repo. Si un proyecto los necesita, irán en `/etc/casa-api.env` en la Pi.

## Despliegue en la Pi

Instalación inicial: usuario `casa-api`, clon en `/opt/casa-api`, venv y servicio `deploy/casa-api.service`.

Para actualizar:

```bash
/opt/casa-api/deploy/actualizar.sh
```
