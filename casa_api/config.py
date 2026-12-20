"""Configuración por variables de entorno (en la Pi: /etc/casa-api.env)."""
import os
from pathlib import Path

# Base de datos SQLite que escribe la tarea diaria 'super' (aquí solo se lee).
CESTA_DB = Path(os.environ.get("CASA_API_CESTA_DB", "/var/lib/casa/cesta/super.db"))

# Peticiones por minuto y por IP antes de responder 429.
LIMITE_POR_MINUTO = int(os.environ.get("CASA_API_LIMITE_POR_MINUTO", "60"))

# Orígenes que pueden llamar a la API desde un navegador (CORS). Solo hay GET públicos
# sin credenciales, así que por defecto se permite cualquiera.
CORS_ORIGINS = [o.strip() for o in os.environ.get("CASA_API_CORS_ORIGINS", "*").split(",") if o.strip()]
