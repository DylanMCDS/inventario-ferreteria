"""CRUD de proveedores."""
import sqlite3


class ProveedorRepetido(Exception):
    """Ya existe un proveedor con ese nombre."""


class ProveedorConProductos(Exception):
    """El proveedor surte productos y no se puede eliminar."""


def crear(conn: sqlite3.Connection, nombre: str, contacto: str | None = None,
          telefono: str | None = None) -> int:
    try:
        cur = conn.execute(
            "INSERT INTO proveedores (nombre, contacto, telefono) VALUES (?, ?, ?)",
            (nombre, contacto, telefono),
        )
    except sqlite3.IntegrityError as exc:
        raise ProveedorRepetido(f"Ya existe el proveedor {nombre}") from exc
    conn.commit()
    return cur.lastrowid


def obtener(conn: sqlite3.Connection, proveedor_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM proveedores WHERE id = ?", (proveedor_id,)).fetchone()


def listar(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM proveedores ORDER BY nombre").fetchall()


def actualizar(conn: sqlite3.Connection, proveedor_id: int, contacto: str | None,
               telefono: str | None) -> None:
    conn.execute(
        "UPDATE proveedores SET contacto = ?, telefono = ? WHERE id = ?",
        (contacto, telefono, proveedor_id),
    )
    conn.commit()


def eliminar(conn: sqlite3.Connection, proveedor_id: int) -> None:
    surtidos = conn.execute(
        "SELECT COUNT(*) FROM productos WHERE proveedor_id = ?", (proveedor_id,)
    ).fetchone()[0]
    if surtidos:
        raise ProveedorConProductos(f"El proveedor {proveedor_id} surte {surtidos} productos")
    conn.execute("DELETE FROM proveedores WHERE id = ?", (proveedor_id,))
    conn.commit()


def productos_de(conn: sqlite3.Connection, proveedor_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM productos WHERE proveedor_id = ? ORDER BY nombre", (proveedor_id,)
    ).fetchall()
