import sqlite3

import pytest
from fastapi.testclient import TestClient

ESQUEMA = """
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
    con.executescript(ESQUEMA)
    con.executemany("INSERT INTO productos VALUES (?,?,?,?,?)", [
        ("leche", "Leche entera", "bonarea", "13*0003", 1),
        ("pollo", "Pechuga de pollo", "bonarea", "13*6312", 1),
        ("viejo", "Producto retirado", "bonarea", "13*1", 0),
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
    monkeypatch.setattr(config, "CESTA_DB", db)
    main._peticiones.clear()
    return TestClient(main.app)


def test_salud(client):
    assert client.get("/api/salud").json()["ok"] is True


def test_resumen_solo_productos_activos(client):
    r = client.get("/api/cesta/resumen").json()
    assert r["productos_cesta"] == 2
    assert r["actualizado"] == "2026-12-20T07:15:00"
    assert r["cesta"] == [{"fecha": "2026-12-19", "total": 5.7, "productos": 1},
                          {"fecha": "2026-12-20", "total": 10.99, "productos": 2}]


def test_productos_ultimo_precio_sin_historial(client):
    r = client.get("/api/cesta/productos")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=300"
    datos = {p["clave"]: p for p in r.json()}
    assert set(datos) == {"leche", "pollo"}
    assert datos["leche"]["ultimo"] == {"fecha": "2026-12-20", "precio": 5.76, "precio_ref": 0.96}
    assert "historial" not in datos["leche"]
    assert datos["pollo"]["aproximado"] is True


def test_productos_con_historial_y_desde(client):
    r = client.get("/api/cesta/productos", params={"historial": True, "desde": "2026-12-20"}).json()
    leche = next(p for p in r if p["clave"] == "leche")
    assert [h["fecha"] for h in leche["historial"]] == ["2026-12-20"]


def test_producto_y_404(client):
    assert len(client.get("/api/cesta/productos/leche").json()["historial"]) == 2
    assert client.get("/api/cesta/productos/no-existe").status_code == 404


def test_solo_get_y_cors(client):
    assert client.post("/api/cesta/resumen").status_code == 405
    r = client.get("/api/salud", headers={"Origin": "https://ejemplo.pages.dev"})
    assert r.headers["access-control-allow-origin"] == "*"


def test_base_de_datos_no_se_modifica(client, tmp_path):
    from casa_api import config
    from casa_api.db import solo_lectura
    with solo_lectura(config.CESTA_DB) as con, pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM precios")


def test_limite_de_peticiones(client, monkeypatch):
    from casa_api import config
    monkeypatch.setattr(config, "LIMITE_POR_MINUTO", 3)
    codigos = [client.get("/api/salud", headers={"X-Forwarded-For": "1.2.3.4"}).status_code for _ in range(4)]
    assert codigos == [200, 200, 200, 429]
    assert client.get("/api/salud", headers={"X-Forwarded-For": "5.6.7.8"}).status_code == 200


def test_sin_base_de_datos_503(client, monkeypatch, tmp_path):
    from casa_api import config
    monkeypatch.setattr(config, "CESTA_DB", tmp_path / "no-existe.db")
    assert client.get("/api/cesta/resumen").status_code == 503
