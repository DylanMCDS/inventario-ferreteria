"""Pruebas de las reglas de negocio (ver reglas_negocio.pdf)."""
from datetime import date

import pytest

from ferreteria import movimientos, productos
from ferreteria.db import conectar

HOY = date(2026, 11, 23)


@pytest.fixture
def conn():
    c = conectar()
    productos.crear(c, "MAR-001", "Martillo de uña 16oz", "Herramienta", 85.0, 149.0, minimo=5)
    productos.crear(c, "TOR-114", 'Tornillo 1/4" (caja 100)', "Fijación", 42.5, 79.0, minimo=10)
    productos.crear(c, "PIN-BLA", "Pintura blanca 4L", "Pintura", 310.0, 489.0, "cubeta", minimo=3)
    movimientos.entrada(c, 1, 20, "compra inicial", HOY)
    movimientos.entrada(c, 2, 50, "compra inicial", HOY)
    return c


@pytest.mark.regla("RN-001")
def test_no_se_deja_el_inventario_en_negativo(conn):
    with pytest.raises(movimientos.ExistenciasInsuficientes):
        movimientos.salida(conn, 1, 21, "venta", HOY)
    assert productos.obtener(conn, 1)["existencias"] == 20


@pytest.mark.regla("RN-001")
def test_se_puede_sacar_justo_lo_que_hay(conn):
    movimientos.salida(conn, 1, 20, "venta", HOY)
    assert productos.obtener(conn, 1)["existencias"] == 0


@pytest.mark.regla("RN-001")
def test_una_venta_incompleta_no_descuenta_nada(conn):
    with pytest.raises(movimientos.ExistenciasInsuficientes):
        movimientos.vender(conn, {1: 2, 3: 1}, HOY)
    assert productos.obtener(conn, 1)["existencias"] == 20


@pytest.mark.regla("RN-002")
def test_el_precio_deja_el_margen_minimo(conn):
    with pytest.raises(productos.MargenInsuficiente):
        productos.crear(conn, "SIE-001", "Sierra", "Herramienta", 100.0, 105.0)
    assert productos.crear(conn, "SIE-002", "Sierra", "Herramienta", 100.0, 110.0)


@pytest.mark.regla("RN-002")
def test_no_se_baja_el_precio_abajo_del_margen(conn):
    with pytest.raises(productos.MargenInsuficiente):
        productos.cambiar_precio(conn, 1, 85.0, 90.0, productos.CLAVE_SUPERVISOR)


@pytest.mark.regla("RN-004")
def test_avisa_cuando_el_producto_llega_al_minimo(conn):
    assert [f["codigo"] for f in productos.bajo_minimo(conn)] == ["PIN-BLA"]
    movimientos.salida(conn, 1, 15, "venta", HOY)
    assert {f["codigo"] for f in productos.bajo_minimo(conn)} == {"PIN-BLA", "MAR-001"}


@pytest.mark.regla("RN-005")
def test_no_se_elimina_un_producto_con_existencias(conn):
    with pytest.raises(productos.ProductoConMovimientos):
        productos.eliminar(conn, 1)


@pytest.mark.regla("RN-005")
def test_no_se_elimina_un_producto_con_movimientos(conn):
    movimientos.salida(conn, 1, 20, "venta", HOY)
    with pytest.raises(productos.ProductoConMovimientos):
        productos.eliminar(conn, 1)


@pytest.mark.regla("RN-005")
def test_se_elimina_un_producto_sin_movimientos(conn):
    productos.eliminar(conn, 3)
    assert productos.obtener(conn, 3) is None


@pytest.mark.regla("RN-006")
def test_todo_movimiento_queda_registrado_con_fecha_y_motivo(conn):
    movimientos.salida(conn, 1, 2, "venta de mostrador", HOY)
    ultimo = movimientos.historial(conn, producto_id=1)[0]
    assert ultimo["motivo"] == "venta de mostrador"
    assert ultimo["fecha"] == HOY.isoformat()
    assert ultimo["usuario"] == "mostrador"


@pytest.mark.regla("RN-006")
def test_un_movimiento_sin_motivo_se_rechaza(conn):
    with pytest.raises(movimientos.MotivoVacio):
        movimientos.entrada(conn, 1, 5, "   ", HOY)
    assert productos.obtener(conn, 1)["existencias"] == 20


@pytest.mark.regla("RN-007")
def test_el_codigo_del_producto_es_unico(conn):
    with pytest.raises(productos.CodigoRepetido):
        productos.crear(conn, "MAR-001", "Otro martillo", "Herramienta", 90.0, 160.0)


@pytest.mark.regla("RN-007")
def test_el_codigo_no_distingue_mayusculas(conn):
    assert productos.por_codigo(conn, "mar-001")["id"] == 1
