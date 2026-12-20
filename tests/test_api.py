import sqlite3

import pytest
from fastapi.testclient import TestClient

# Schema of the database written by the daily price job on the Pi (table/column names in Spanish).
SCHEMA = """
CREATE TABLE productos (clave TEXT PRIMARY KEY, nombre TEXT NOT NULL, super TEXT NOT NULL,
                        id_super TEXT NOT NULL, activo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE precios (fecha TEXT NOT NULL, clave TEXT NOT NULL, nombre_super TEXT, precio REAL NOT NULL,
                      precio_ref REAL, unidad_ref TEXT, formato TEXT, aproximado INTEGER NOT NULL DEFAULT 0,
                      PRIMARY KEY (fecha, clave));
CREATE TABLE ejecuciones (inicio TEXT NOT NULL, ok INTEGER, fallos INTEGER, detalle TEXT);
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "super.db"
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO productos VALUES (?,?,?,?,?)", [
        ("leche", "Leche entera", "bonarea", "13*0003", 1),
        ("pollo", "Pechuga de pollo", "bonarea", "13*6312", 1),
        ("viejo", "Retired product", "bonarea", "13*1", 0),
    ])
    con.executemany("INSERT INTO precios VALUES (?,?,?,?,?,?,?,?)", [
        ("2026-12-19", "leche", "Llet sencera", 5.70, 0.95, "l", "6 l", 0),
        ("2026-12-20", "leche", "Llet sencera", 5.76, 0.96, "l", "6 l", 0),
        ("2026-12-20", "pollo", "Pit de pollastre", 5.23, 6.6, "kg", "aprox. 792 g", 1),
        ("2026-12-20", "viejo", "Retirat", 1.00, None, None, None, 0),
    ])
    con.execute("INSERT INTO ejecuciones VALUES ('2026-12-20T07:15:00', 2, 0, NULL)")
    con.commit()
    con.close()
    from casa_api import config, main
    monkeypatch.setattr(config, "BASKET_DB", db)
    main._requests.clear()
    return TestClient(main.app)


def test_healthz(client):
    assert client.get("/api/healthz").json()["status"] == "ok"


def test_summary_only_active_products(client):
    r = client.get("/api/basket/summary").json()
    assert r["store"] == "bonÀrea"
    assert r["basket_size"] == 2
    assert r["updated_at"] == "2026-12-20T07:15:00"
    assert r["days"] == [{"date": "2026-12-19", "total": 5.7, "products": 1},
                         {"date": "2026-12-20", "total": 10.99, "products": 2}]


def test_products_latest_price_without_history(client):
    r = client.get("/api/basket/products")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=300"
    by_key = {p["key"]: p for p in r.json()}
    assert set(by_key) == {"leche", "pollo"}
    assert by_key["leche"]["latest"] == {"date": "2026-12-20", "price": 5.76, "unit_price": 0.96}
    assert by_key["leche"]["unit"] == "l" and by_key["leche"]["package"] == "6 l"
    assert "history" not in by_key["leche"]
    assert by_key["pollo"]["approximate"] is True


def test_products_with_history_since(client):
    r = client.get("/api/basket/products", params={"history": True, "since": "2026-12-20"}).json()
    milk = next(p for p in r if p["key"] == "leche")
    assert [h["date"] for h in milk["history"]] == ["2026-12-20"]


def test_product_and_404(client):
    assert len(client.get("/api/basket/products/leche").json()["history"]) == 2
    assert client.get("/api/basket/products/missing").status_code == 404


def test_get_only_and_cors(client):
    assert client.post("/api/basket/summary").status_code == 405
    r = client.get("/api/healthz", headers={"Origin": "https://example.pages.dev"})
    assert r.headers["access-control-allow-origin"] == "*"


def test_database_is_read_only(client):
    from casa_api import config
    from casa_api.db import read_only
    with read_only(config.BASKET_DB) as con, pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM precios")


def test_rate_limit(client, monkeypatch):
    from casa_api import config
    monkeypatch.setattr(config, "RATE_LIMIT_PER_MINUTE", 3)
    codes = [client.get("/api/healthz", headers={"X-Forwarded-For": "1.2.3.4"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert client.get("/api/healthz", headers={"X-Forwarded-For": "5.6.7.8"}).status_code == 200


def test_missing_database_503(client, monkeypatch, tmp_path):
    from casa_api import config
    monkeypatch.setattr(config, "BASKET_DB", tmp_path / "missing.db")
    assert client.get("/api/basket/summary").status_code == 503
