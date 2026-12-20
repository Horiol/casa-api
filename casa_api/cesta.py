"""/api/cesta — precios diarios de la cesta de la compra (bonÀrea).

Los datos los guarda la tarea 'super' de casa-pi; aquí solo se leen.
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from . import config
from .db import solo_lectura

router = APIRouter(prefix="/cesta", tags=["cesta"])
SUPER = "bonÀrea"


class Precio(BaseModel):
    fecha: date
    precio: float
    """€ que se pagan por la unidad de venta (un pack, una bandeja…)."""
    precio_ref: Optional[float] = None
    """€ por kg, l o u. según `unidad_ref`."""


class Producto(BaseModel):
    clave: str
    nombre: str
    nombre_super: Optional[str] = None
    formato: Optional[str] = None
    unidad_ref: Optional[str] = None
    aproximado: bool = False
    """Producto a peso (carne, fruta): el precio es de una pieza media; comparar por `precio_ref`."""
    ultimo: Optional[Precio] = None
    historial: Optional[list[Precio]] = None


class DiaCesta(BaseModel):
    fecha: date
    total: float
    productos: int
    """Cuántos productos de la cesta tenían precio ese día."""


class Resumen(BaseModel):
    super: str
    actualizado: Optional[str] = None
    productos_cesta: int
    cesta: list[DiaCesta]


def _precios(con, clave, desde=None):
    sql = "SELECT fecha, precio, precio_ref FROM precios WHERE clave=?"
    args = [clave]
    if desde:
        sql += " AND fecha>=?"
        args.append(desde.isoformat())
    return [Precio(**dict(r)) for r in con.execute(sql + " ORDER BY fecha", args)]


def _producto(con, fila, historial: bool, desde=None):
    ult = con.execute("""SELECT fecha, precio, precio_ref, nombre_super, formato, unidad_ref, aproximado
                         FROM precios WHERE clave=? ORDER BY fecha DESC LIMIT 1""", (fila["clave"],)).fetchone()
    p = Producto(clave=fila["clave"], nombre=fila["nombre"])
    if ult:
        p.nombre_super, p.formato, p.unidad_ref = ult["nombre_super"], ult["formato"], ult["unidad_ref"]
        p.aproximado = bool(ult["aproximado"])
        p.ultimo = Precio(fecha=ult["fecha"], precio=ult["precio"], precio_ref=ult["precio_ref"])
    if historial:
        p.historial = _precios(con, fila["clave"], desde)
    return p


@router.get("/resumen", response_model=Resumen, summary="Total de la cesta por día")
def resumen():
    with solo_lectura(config.CESTA_DB) as con:
        n = con.execute("SELECT COUNT(*) FROM productos WHERE activo=1").fetchone()[0]
        dias = con.execute("""SELECT fecha, ROUND(SUM(precio), 2) AS total, COUNT(*) AS productos FROM precios
                              WHERE clave IN (SELECT clave FROM productos WHERE activo=1)
                              GROUP BY fecha ORDER BY fecha""").fetchall()
        ult = con.execute("SELECT MAX(inicio) FROM ejecuciones WHERE ok>0").fetchone()[0]
    return Resumen(super=SUPER, actualizado=ult, productos_cesta=n, cesta=[DiaCesta(**dict(d)) for d in dias])


@router.get("/productos", response_model=list[Producto], response_model_exclude_none=True,
            summary="Productos de la cesta con su último precio")
def productos(historial: bool = Query(False, description="Incluir todos los precios de cada producto"),
              desde: Optional[date] = Query(None, description="Solo precios desde esta fecha (AAAA-MM-DD)")):
    with solo_lectura(config.CESTA_DB) as con:
        filas = con.execute("SELECT clave, nombre FROM productos WHERE activo=1 ORDER BY rowid").fetchall()
        return [_producto(con, f, historial, desde) for f in filas]


@router.get("/productos/{clave}", response_model=Producto, response_model_exclude_none=True,
            summary="Un producto con su historial de precios")
def producto(clave: str, desde: Optional[date] = Query(None, description="Solo precios desde esta fecha")):
    with solo_lectura(config.CESTA_DB) as con:
        f = con.execute("SELECT clave, nombre FROM productos WHERE clave=?", (clave,)).fetchone()
        if not f:
            raise HTTPException(404, f"No existe el producto «{clave}»")
        return _producto(con, f, True, desde)
