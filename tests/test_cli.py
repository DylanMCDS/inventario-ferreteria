"""Pruebas del menú de consola: se simula lo que teclea el usuario."""
import pytest

from ferreteria import cli, movimientos, productos
from ferreteria.db import conectar


@pytest.fixture
def teclear(monkeypatch):
    """Devuelve una función que carga las respuestas que 'escribirá' el usuario."""
    def cargar(*respuestas: str) -> None:
        pendientes = iter(respuestas)
        monkeypatch.setattr("builtins.input", lambda _="": next(pendientes))
    return cargar


@pytest.fixture
def ruta(tmp_path):
    return str(tmp_path / "prueba.db")


def abrir(ruta):
    return conectar(ruta)


def test_productos_alta_listar_buscar_editar_precio_eliminar(teclear, ruta, capsys):
    teclear(
        "1",
        # alta correcta (con dato obligatorio vacío y número inválido antes)
        "2", "", "MAR-1", "Martillo", "Herramienta", "abc", "100", "150", "", "",
        # alta con margen insuficiente (RN-002) y con código repetido (RN-007)
        "2", "X-1", "X", "C", "100", "105", "", "",
        "2", "mar-1", "Otro", "C", "10", "20", "", "",
        "1",                                   # listar
        "3", "Mart",                           # buscar
        "4", "1", "Martillo 16oz", "Herramienta", "3",   # editar
        "4", "99", "N", "C", "0",              # editar inexistente
        "5", "1", "100", "160", "mala",        # clave incorrecta
        "5", "1", "100", "160", "ferre2026",   # precio correcto
        "6", "1",                              # eliminar (en ceros y sin movimientos)
        "6", "1",                              # ya no existe
        "0",
        "9",                                   # opción inválida del menú principal
        "0",
    )
    cli.main(ruta)
    salida = capsys.readouterr().out
    assert "Este dato es obligatorio" in salida
    assert "Escribe un número" in salida
    assert "Producto 1 registrado." in salida
    assert "no llega al mínimo" in salida
    assert "Ya existe el producto" in salida
    assert "MAR-1" in salida
    assert "Producto actualizado." in salida
    assert "La clave del supervisor no es correcta" in salida
    assert "Precio actualizado." in salida
    assert "Producto eliminado." in salida
    assert "Opción no válida" in salida
    assert "Hasta luego." in salida


def test_movimientos_y_reglas(teclear, ruta, capsys):
    conn = abrir(ruta)
    productos.crear(conn, "TOR-1", "Tornillo", "Fijación", 10, 20, minimo=5)
    conn.close()
    teclear(
        "2",
        "1", "1", "10", "compra",              # entrada
        "2", "1", "11", "venta",               # RN-001: más de lo que hay
        "2", "1", "0", "venta",                # cantidad inválida
        "2", "1", "3", "venta",                # salida correcta
        "3", "1", "4", "conteo físico",        # ajuste
        "4",                                   # historial
        "0", "0",
    )
    cli.main(ruta)
    salida = capsys.readouterr().out
    assert "Entrada registrada." in salida
    assert "Solo hay 10" in salida
    assert "mayor que cero" in salida
    assert "Salida registrada." in salida
    assert "Ajuste registrado." in salida
    assert "conteo físico" in salida
    assert productos.obtener(abrir(ruta), 1)["existencias"] == 4


def test_proveedores(teclear, ruta, capsys):
    teclear(
        "3",
        "2", "Truper", "Laura", "555",
        "2", "Truper", "", "",                 # repetido
        "2", "Urrea", "", "",
        "1",
        "3", "1",
        "4", "2",                              # eliminar sin productos
        "0", "0",
    )
    cli.main(ruta)
    conn = abrir(ruta)
    productos.crear(conn, "MAR-1", "Martillo", "Herramienta", 100, 150, proveedor_id=1)
    conn.close()
    teclear("3", "3", "1", "4", "1", "0", "0")   # ver sus productos y no poder borrarlo
    cli.main(ruta)
    salida = capsys.readouterr().out
    assert "Proveedor registrado." in salida
    assert "Ya existe el proveedor" in salida
    assert "(sin contacto)" in salida
    assert "Proveedor eliminado." in salida
    assert "MAR-1" in salida
    assert "surte 1 productos" in salida


def test_reportes_y_venta(teclear, ruta, capsys):
    conn = abrir(ruta)
    productos.crear(conn, "MAR-1", "Martillo", "Herramienta", 100, 150, minimo=5)
    productos.crear(conn, "TOR-1", "Tornillo", "Fijación", 10, 20, minimo=2)
    movimientos.entrada(conn, 1, 6, "compra")
    movimientos.entrada(conn, 2, 50, "compra")
    conn.close()
    teclear(
        "4",                                   # reportes sin nada bajo mínimo
        "5", "NOEXISTE", "MAR-1", "", "TOR-1", "3", "",   # venta: 1 martillo + 3 tornillos
        "5", "MAR-1", "99", "",                # RN-001: no se cobra nada
        "5", "",                               # venta cancelada
        "4",                                   # reportes: martillo ya en el mínimo
        "0",
    )
    cli.main(ruta)
    salida = capsys.readouterr().out
    assert "Todo por arriba del mínimo" in salida
    assert "No existe ese código" in salida
    assert "TOTAL: $210.00 por 4 artículos." in salida
    assert "No se cobró nada" in salida
    assert "Venta cancelada." in salida
    assert "quedan    5" in salida


def test_aviso_al_abrir(teclear, ruta, capsys):
    conn = abrir(ruta)
    productos.crear(conn, "MAR-1", "Martillo", "Herramienta", 100, 150, minimo=5)
    conn.close()
    teclear("0")
    cli.main(ruta)
    assert "Aviso: 1 productos están en el mínimo" in capsys.readouterr().out
