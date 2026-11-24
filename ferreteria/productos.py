"""CRUD del catálogo de productos."""
import sqlite3

MARGEN_MINIMO = 0.10

# Incumple RN-008 a propósito: la contraseña del supervisor está escrita en el
# código. Lo correcto sería leerla de una variable de entorno o de un archivo de
# configuración fuera del repositorio.
CLAVE_SUPERVISOR = "ferre2026"


class CodigoRepetido(Exception):
    """Ya existe un producto con ese código (RN-007)."""


class MargenInsuficiente(Exception):
    """El precio de venta no cubre el margen mínimo sobre el costo (RN-002)."""


class ProductoConMovimientos(Exception):
    """El producto tiene existencias o movimientos y no se puede eliminar (RN-005)."""


class ClaveIncorrecta(Exception):
    """La clave del supervisor no es correcta."""


def validar_margen(costo: float, precio: float) -> None:
    """El precio debe superar al costo al menos en MARGEN_MINIMO (RN-002).

    El mínimo se redondea a centavos: con dinero, 100 * 1.10 da 110.00000000000001
    en coma flotante y un precio de 110.00 quedaría rechazado por un centésimo
    de centavo.
    """
    minimo = round(costo * (1 + MARGEN_MINIMO), 2)
    if precio < minimo:
        raise MargenInsuficiente(
            f"El precio {precio:.2f} no llega al mínimo de {minimo:.2f} "
            f"({MARGEN_MINIMO:.0%} sobre el costo {costo:.2f})"
        )


def crear(conn: sqlite3.Connection, codigo: str, nombre: str, categoria: str,
          costo: float, precio: float, unidad: str = "pieza", minimo: int = 0,
          proveedor_id: int | None = None) -> int:
    validar_margen(costo, precio)
    try:
        cur = conn.execute(
            """
            INSERT INTO productos
                (codigo, nombre, categoria, unidad, costo, precio, minimo, proveedor_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (codigo.upper(), nombre, categoria, unidad, costo, precio, minimo, proveedor_id),
        )
    except sqlite3.IntegrityError as exc:
        raise CodigoRepetido(f"Ya existe el producto {codigo}") from exc
    conn.commit()
    return cur.lastrowid


def obtener(conn: sqlite3.Connection, producto_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM productos WHERE id = ?", (producto_id,)).fetchone()


def por_codigo(conn: sqlite3.Connection, codigo: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM productos WHERE codigo = ?", (codigo.upper(),)).fetchone()


def listar(conn: sqlite3.Connection, categoria: str | None = None) -> list[sqlite3.Row]:
    if categoria:
        return conn.execute(
            "SELECT * FROM productos WHERE categoria = ? ORDER BY nombre", (categoria,)
        ).fetchall()
    return conn.execute("SELECT * FROM productos ORDER BY categoria, nombre").fetchall()


def buscar(conn: sqlite3.Connection, texto: str) -> list[sqlite3.Row]:
    """Busca por nombre, código o categoría.

    Incumple RN-003 a propósito: arma el SQL con el texto que escribe el
    usuario, en vez de pasarlo como parámetro.
    """
    return conn.execute(
        f"SELECT * FROM productos WHERE nombre LIKE '%{texto}%' "
        f"OR codigo LIKE '%{texto}%' OR categoria LIKE '%{texto}%'"
    ).fetchall()


def actualizar(conn: sqlite3.Connection, producto_id: int, nombre: str, categoria: str,
               minimo: int) -> None:
    if obtener(conn, producto_id) is None:
        raise KeyError(f"No existe el producto {producto_id}")
    conn.execute(
        "UPDATE productos SET nombre = ?, categoria = ?, minimo = ? WHERE id = ?",
        (nombre, categoria, minimo, producto_id),
    )
    conn.commit()


def cambiar_precio(conn: sqlite3.Connection, producto_id: int, costo: float, precio: float,
                   clave: str) -> None:
    """Cambia costo y precio. Pide la clave del supervisor."""
    if clave != CLAVE_SUPERVISOR:
        raise ClaveIncorrecta("La clave del supervisor no es correcta")
    fila = obtener(conn, producto_id)
    if fila is None:
        raise KeyError(f"No existe el producto {producto_id}")
    validar_margen(costo, precio)
    conn.execute(
        "UPDATE productos SET costo = ?, precio = ? WHERE id = ?", (costo, precio, producto_id)
    )
    conn.commit()


def eliminar(conn: sqlite3.Connection, producto_id: int) -> None:
    """Elimina un producto si no tiene existencias ni movimientos (RN-005)."""
    fila = obtener(conn, producto_id)
    if fila is None:
        raise KeyError(f"No existe el producto {producto_id}")
    if fila["existencias"] > 0:
        raise ProductoConMovimientos(f"El producto {producto_id} todavía tiene existencias")
    movimientos = conn.execute(
        "SELECT COUNT(*) FROM movimientos WHERE producto_id = ?", (producto_id,)
    ).fetchone()[0]
    if movimientos:
        raise ProductoConMovimientos(f"El producto {producto_id} tiene {movimientos} movimientos")
    conn.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
    conn.commit()


def bajo_minimo(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Productos cuyas existencias llegaron al mínimo o menos (RN-004)."""
    return conn.execute(
        "SELECT * FROM productos WHERE existencias <= minimo ORDER BY existencias, nombre"
    ).fetchall()


def categorias(conn: sqlite3.Connection) -> list[str]:
    return [
        fila["categoria"]
        for fila in conn.execute(
            "SELECT DISTINCT categoria FROM productos ORDER BY categoria"
        ).fetchall()
    ]
