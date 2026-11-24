"""Pruebas del catálogo, los movimientos, los proveedores y los reportes."""
from datetime import date

import pytest

from ferreteria import movimientos, productos, proveedores, reportes
from ferreteria.db import conectar

HOY = date(2026, 11, 23)


@pytest.fixture
def conn():
    c = conectar()
    proveedores.crear(c, "Truper", "Ventas", "55-1234-5678")
    productos.crear(c, "MAR-001", "Martillo de uña 16oz", "Herramienta", 85.0, 149.0,
                    minimo=5, proveedor_id=1)
    productos.crear(c, "TOR-114", 'Tornillo 1/4" (caja 100)', "Fijación", 42.5, 79.0, minimo=10)
    movimientos.entrada(c, 1, 20, "compra inicial", HOY)
    movimientos.entrada(c, 2, 50, "compra inicial", HOY)
    return c


def test_alta_y_consulta_de_producto(conn):
    nuevo = productos.crear(conn, "DES-PLA", "Desarmador plano", "Herramienta", 30.0, 59.0)
    assert productos.obtener(conn, nuevo)["codigo"] == "DES-PLA"
    assert productos.por_codigo(conn, "DES-PLA")["nombre"] == "Desarmador plano"


def test_listar_por_categoria(conn):
    assert len(productos.listar(conn, "Herramienta")) == 1
    assert len(productos.listar(conn)) == 2


def test_categorias(conn):
    assert productos.categorias(conn) == ["Fijación", "Herramienta"]


def test_buscar_producto(conn):
    assert len(productos.buscar(conn, "Martillo")) == 1
    assert len(productos.buscar(conn, "Herramienta")) == 1
    assert productos.buscar(conn, "nada") == []


def test_actualizar_producto(conn):
    productos.actualizar(conn, 1, "Martillo de uña", "Herramienta manual", 8)
    fila = productos.obtener(conn, 1)
    assert fila["categoria"] == "Herramienta manual"
    assert fila["minimo"] == 8


def test_actualizar_producto_inexistente(conn):
    with pytest.raises(KeyError):
        productos.actualizar(conn, 99, "X", "Y", 1)


def test_cambiar_precio_con_clave_correcta(conn):
    productos.cambiar_precio(conn, 1, 90.0, 169.0, productos.CLAVE_SUPERVISOR)
    assert productos.obtener(conn, 1)["precio"] == 169.0


def test_cambiar_precio_con_clave_incorrecta(conn):
    with pytest.raises(productos.ClaveIncorrecta):
        productos.cambiar_precio(conn, 1, 90.0, 169.0, "otra")


def test_entrada_suma_existencias(conn):
    movimientos.entrada(conn, 1, 10, "compra", HOY)
    assert productos.obtener(conn, 1)["existencias"] == 30


def test_salida_resta_existencias(conn):
    movimientos.salida(conn, 1, 5, "venta", HOY)
    assert productos.obtener(conn, 1)["existencias"] == 15


def test_cantidad_cero_o_negativa_se_rechaza(conn):
    with pytest.raises(movimientos.CantidadInvalida):
        movimientos.entrada(conn, 1, 0, "compra", HOY)
    with pytest.raises(movimientos.CantidadInvalida):
        movimientos.salida(conn, 1, -3, "venta", HOY)


def test_movimiento_de_un_producto_inexistente(conn):
    with pytest.raises(KeyError):
        movimientos.entrada(conn, 99, 1, "compra", HOY)
    with pytest.raises(KeyError):
        movimientos.salida(conn, 99, 1, "venta", HOY)


def test_ajuste_por_inventario_fisico(conn):
    movimientos.ajuste(conn, 1, 18, "inventario físico de noviembre", HOY)
    assert productos.obtener(conn, 1)["existencias"] == 18
    ultimo = movimientos.historial(conn, producto_id=1)[0]
    assert ultimo["tipo"] == "ajuste"
    assert ultimo["cantidad"] == -2


def test_ajuste_negativo_se_rechaza(conn):
    with pytest.raises(movimientos.ExistenciasInsuficientes):
        movimientos.ajuste(conn, 1, -1, "error de captura", HOY)


def test_historial_filtrado_por_tipo(conn):
    movimientos.salida(conn, 1, 2, "venta", HOY)
    assert len(movimientos.historial(conn, tipo="entrada")) == 2
    assert len(movimientos.historial(conn, tipo="salida")) == 1


def test_venta_de_mostrador(conn):
    venta = movimientos.vender(conn, {1: 2, 2: 3}, HOY)
    assert venta["articulos"] == 5
    assert venta["total"] == round(149.0 * 2 + 79.0 * 3, 2)
    assert productos.obtener(conn, 1)["existencias"] == 18


def test_venta_de_un_producto_inexistente(conn):
    with pytest.raises(KeyError):
        movimientos.vender(conn, {99: 1}, HOY)


def test_alta_y_consulta_de_proveedor(conn):
    assert proveedores.obtener(conn, 1)["nombre"] == "Truper"
    assert len(proveedores.productos_de(conn, 1)) == 1


def test_proveedor_repetido(conn):
    with pytest.raises(proveedores.ProveedorRepetido):
        proveedores.crear(conn, "Truper")


def test_actualizar_proveedor(conn):
    proveedores.actualizar(conn, 1, "Compras", "55-0000-0000")
    assert proveedores.obtener(conn, 1)["contacto"] == "Compras"


def test_no_se_elimina_un_proveedor_con_productos(conn):
    with pytest.raises(proveedores.ProveedorConProductos):
        proveedores.eliminar(conn, 1)


def test_valor_del_inventario(conn):
    datos = reportes.valor_inventario(conn)
    assert datos["piezas"] == 70
    assert datos["costo"] == round(85.0 * 20 + 42.5 * 50, 2)
    assert datos["utilidad_esperada"] == round(datos["venta"] - datos["costo"], 2)


def test_resumen(conn):
    datos = reportes.resumen(conn)
    assert datos["productos"] == 2
    assert datos["proveedores"] == 1
    assert datos["movimientos"] == 2


def test_mas_vendidos(conn):
    movimientos.salida(conn, 2, 12, "venta", HOY)
    movimientos.salida(conn, 1, 3, "venta", HOY)
    top = reportes.mas_vendidos(conn)
    assert top[0]["codigo"] == "TOR-114"
    assert top[0]["piezas"] == 12


def test_reporte_por_categoria(conn):
    filas = reportes.por_categoria(conn)
    assert {f["categoria"] for f in filas} == {"Herramienta", "Fijación"}


@pytest.mark.parametrize("vender, esperado", [(0, "suficiente"), (20, "agotado")])
def test_sugerencia_de_compra(conn, vender, esperado):
    if vender:
        movimientos.salida(conn, 1, vender, "venta", HOY)
    assert reportes.sugerencia_de_compra(conn, 1, HOY)["estado"] == esperado


def test_sugerencia_de_producto_sin_surtir(conn):
    nuevo = productos.crear(conn, "NUE-001", "Producto nuevo", "Varios", 10.0, 20.0, minimo=4)
    sugerencia = reportes.sugerencia_de_compra(conn, nuevo, HOY)
    assert sugerencia["estado"] == "nunca surtido"
    assert sugerencia["pedir"] == 4


def test_sugerencia_de_producto_inexistente(conn):
    assert reportes.sugerencia_de_compra(conn, 99, HOY)["estado"] == "desconocido"
