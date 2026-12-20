"""/api/basket — daily prices of a grocery basket (bonÀrea).

A daily job on casa-pi stores the prices in SQLite; this module only reads them.
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from . import config
from .db import read_only

router = APIRouter(prefix="/basket", tags=["basket"])
STORE = "bonÀrea"


class Price(BaseModel):
    date: date
    price: float = Field(description="€ paid for the unit of sale (a pack, a tray…)")
    unit_price: Optional[float] = Field(None, description="€ per kg, l or unit, see `unit`")


class Product(BaseModel):
    key: str
    name: str
    store_name: Optional[str] = Field(None, description="Product name in the store")
    package: Optional[str] = Field(None, description="Package size, e.g. '6 l' or 'approx. 792 g'")
    unit: Optional[str] = Field(None, description="Unit of `unit_price`: 'kg', 'l' or 'u.'")
    approximate: bool = Field(False, description="Sold by weight (meat, fruit): `price` is for an average "
                                                 "piece, so compare `unit_price`")
    latest: Optional[Price] = None
    history: Optional[list[Price]] = None


class BasketDay(BaseModel):
    date: date
    total: float
    products: int = Field(description="How many basket products had a price that day")


class Summary(BaseModel):
    store: str
    updated_at: Optional[str] = Field(None, description="Last successful price update (local time)")
    basket_size: int
    days: list[BasketDay]


def _prices(con, key, since=None):
    sql = "SELECT fecha, precio, precio_ref FROM precios WHERE clave=?"
    args = [key]
    if since:
        sql += " AND fecha>=?"
        args.append(since.isoformat())
    return [Price(date=r["fecha"], price=r["precio"], unit_price=r["precio_ref"])
            for r in con.execute(sql + " ORDER BY fecha", args)]


def _product(con, row, with_history: bool, since=None):
    last = con.execute("""SELECT fecha, precio, precio_ref, nombre_super, formato, unidad_ref, aproximado
                          FROM precios WHERE clave=? ORDER BY fecha DESC LIMIT 1""", (row["clave"],)).fetchone()
    p = Product(key=row["clave"], name=row["nombre"])
    if last:
        p.store_name, p.package, p.unit = last["nombre_super"], last["formato"], last["unidad_ref"]
        p.approximate = bool(last["aproximado"])
        p.latest = Price(date=last["fecha"], price=last["precio"], unit_price=last["precio_ref"])
    if with_history:
        p.history = _prices(con, row["clave"], since)
    return p


@router.get("/summary", response_model=Summary, summary="Basket total per day")
def summary():
    with read_only(config.BASKET_DB) as con:
        size = con.execute("SELECT COUNT(*) FROM productos WHERE activo=1").fetchone()[0]
        days = con.execute("""SELECT fecha, ROUND(SUM(precio), 2) AS total, COUNT(*) AS n FROM precios
                              WHERE clave IN (SELECT clave FROM productos WHERE activo=1)
                              GROUP BY fecha ORDER BY fecha""").fetchall()
        updated = con.execute("SELECT MAX(inicio) FROM ejecuciones WHERE ok>0").fetchone()[0]
    return Summary(store=STORE, updated_at=updated, basket_size=size,
                   days=[BasketDay(date=d["fecha"], total=d["total"], products=d["n"]) for d in days])


@router.get("/products", response_model=list[Product], response_model_exclude_none=True,
            summary="Basket products with their latest price")
def products(history: bool = Query(False, description="Include every price of each product"),
             since: Optional[date] = Query(None, description="Only prices from this date (YYYY-MM-DD)")):
    with read_only(config.BASKET_DB) as con:
        rows = con.execute("SELECT clave, nombre FROM productos WHERE activo=1 ORDER BY rowid").fetchall()
        return [_product(con, r, history, since) for r in rows]


@router.get("/products/{key}", response_model=Product, response_model_exclude_none=True,
            summary="One product with its price history")
def product(key: str, since: Optional[date] = Query(None, description="Only prices from this date (YYYY-MM-DD)")):
    with read_only(config.BASKET_DB) as con:
        row = con.execute("SELECT clave, nombre FROM productos WHERE clave=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, f"Product '{key}' not found")
        return _product(con, row, True, since)
