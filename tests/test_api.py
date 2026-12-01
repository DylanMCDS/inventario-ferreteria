"""Pruebas de la API REST: las reglas de negocio se cumplen también por HTTP."""
import pytest
from fastapi.testclient import TestClient

from ferreteria.api import crear_app


@pytest.fixture
def cliente():
    c = TestClient(crear_app(":memory:"))
    c.post("/proveedores", json={"nombre": "Truper"})
    c.post("/productos", json={"codigo": "MAR-001", "nombre": "Martillo", "categoria": "Herramienta",
                               "costo": 85, "precio": 149, "minimo": 5, "proveedor_id": 1})
    c.post("/movimientos/entrada", json={"producto_id": 1, "cantidad": 20, "motivo": "compra inicial"})
    return c


def test_crud_basico(cliente):
    assert cliente.get("/productos/1").json()["existencias"] == 20
    r = cliente.put("/productos/1", json={"nombre": "Martillo 16oz", "categoria": "Herramienta",
                                          "minimo": 3})
    assert r.status_code == 200 and r.json()["nombre"] == "Martillo 16oz"
    assert cliente.get("/productos/99").status_code == 404
    assert len(cliente.get("/proveedores").json()) == 1


@pytest.mark.regla("RN-001")
def test_api_no_deja_inventario_negativo(cliente):
    r = cliente.post("/movimientos/salida", json={"producto_id": 1, "cantidad": 21, "motivo": "venta"})
    assert r.status_code == 422
    assert cliente.get("/productos/1").json()["existencias"] == 20


@pytest.mark.regla("RN-001")
def test_api_venta_todo_o_nada(cliente):
    cliente.post("/productos", json={"codigo": "TOR-1", "nombre": "Tornillo", "categoria": "Fijación",
                                     "costo": 10, "precio": 20})
    r = cliente.post("/ventas", json={"articulos": [{"producto_id": 1, "cantidad": 2},
                                                    {"producto_id": 2, "cantidad": 1}]})
    assert r.status_code == 422
    assert cliente.get("/productos/1").json()["existencias"] == 20


@pytest.mark.regla("RN-002")
def test_api_rechaza_margen_insuficiente(cliente):
    r = cliente.post("/productos", json={"codigo": "X-1", "nombre": "X", "categoria": "C",
                                         "costo": 100, "precio": 105})
    assert r.status_code == 422


@pytest.mark.regla("RN-004")
def test_api_bajo_minimo(cliente):
    cliente.post("/movimientos/salida", json={"producto_id": 1, "cantidad": 15, "motivo": "venta"})
    assert [p["codigo"] for p in cliente.get("/productos/bajo-minimo").json()] == ["MAR-001"]


@pytest.mark.regla("RN-005")
def test_api_no_elimina_con_existencias(cliente):
    assert cliente.delete("/productos/1").status_code == 409


@pytest.mark.regla("RN-006")
def test_api_movimiento_sin_motivo(cliente):
    r = cliente.post("/movimientos/salida", json={"producto_id": 1, "cantidad": 1, "motivo": "  "})
    assert r.status_code == 422
    assert len(cliente.get("/movimientos").json()) == 1


@pytest.mark.regla("RN-007")
def test_api_codigo_unico(cliente):
    r = cliente.post("/productos", json={"codigo": "mar-001", "nombre": "Otro", "categoria": "C",
                                         "costo": 10, "precio": 20})
    assert r.status_code == 409
