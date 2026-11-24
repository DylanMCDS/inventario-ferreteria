"""Entradas, salidas y ajustes de inventario."""
import sqlite3
from datetime import date

from ferreteria import productos


class ExistenciasInsuficientes(Exception):
    """La salida deja el inventario en negativo (RN-001)."""


class CantidadInvalida(Exception):
    """La cantidad del movimiento debe ser mayor que cero."""


class MotivoVacio(Exception):
    """Todo movimiento necesita un motivo (RN-006)."""


def _registrar(conn: sqlite3.Connection, producto_id: int, tipo: str, cantidad: int,
               motivo: str, hoy: date | None, usuario: str) -> int:
    motivo = (motivo or "").strip()
    if not motivo:
        raise MotivoVacio("El movimiento necesita un motivo")
    cur = conn.execute(
        "INSERT INTO movimientos (producto_id, tipo, cantidad, motivo, fecha, usuario) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (producto_id, tipo, cantidad, motivo, (hoy or date.today()).isoformat(), usuario),
    )
    return cur.lastrowid


def entrada(conn: sqlite3.Connection, producto_id: int, cantidad: int, motivo: str = "compra",
            hoy: date | None = None, usuario: str = "mostrador") -> int:
    """Suma existencias al producto y deja el movimiento registrado."""
    if cantidad <= 0:
        raise CantidadInvalida("La cantidad debe ser mayor que cero")
    if productos.obtener(conn, producto_id) is None:
        raise KeyError(f"No existe el producto {producto_id}")
    movimiento = _registrar(conn, producto_id, "entrada", cantidad, motivo, hoy, usuario)
    conn.execute(
        "UPDATE productos SET existencias = existencias + ? WHERE id = ?", (cantidad, producto_id)
    )
    conn.commit()
    return movimiento


def salida(conn: sqlite3.Connection, producto_id: int, cantidad: int, motivo: str = "venta",
           hoy: date | None = None, usuario: str = "mostrador") -> int:
    """Descuenta existencias. No deja el inventario en negativo (RN-001)."""
    if cantidad <= 0:
        raise CantidadInvalida("La cantidad debe ser mayor que cero")
    fila = productos.obtener(conn, producto_id)
    if fila is None:
        raise KeyError(f"No existe el producto {producto_id}")
    if cantidad > fila["existencias"]:
        raise ExistenciasInsuficientes(
            f"Solo hay {fila['existencias']} de {fila['nombre']} y se piden {cantidad}"
        )
    movimiento = _registrar(conn, producto_id, "salida", cantidad, motivo, hoy, usuario)
    conn.execute(
        "UPDATE productos SET existencias = existencias - ? WHERE id = ?", (cantidad, producto_id)
    )
    conn.commit()
    return movimiento


def ajuste(conn: sqlite3.Connection, producto_id: int, nuevas_existencias: int, motivo: str,
           hoy: date | None = None, usuario: str = "supervisor") -> int:
    """Deja las existencias en el número contado en el inventario físico."""
    if nuevas_existencias < 0:
        raise ExistenciasInsuficientes("Las existencias no pueden quedar en negativo")
    fila = productos.obtener(conn, producto_id)
    if fila is None:
        raise KeyError(f"No existe el producto {producto_id}")
    diferencia = nuevas_existencias - fila["existencias"]
    movimiento = _registrar(conn, producto_id, "ajuste", diferencia, motivo, hoy, usuario)
    conn.execute(
        "UPDATE productos SET existencias = ? WHERE id = ?", (nuevas_existencias, producto_id)
    )
    conn.commit()
    return movimiento


def historial(conn: sqlite3.Connection, producto_id: int | None = None,
              tipo: str | None = None) -> list[sqlite3.Row]:
    sql = """
        SELECT m.*, p.codigo, p.nombre
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
    """
    condiciones, valores = [], []
    if producto_id is not None:
        condiciones.append("m.producto_id = ?")
        valores.append(producto_id)
    if tipo is not None:
        condiciones.append("m.tipo = ?")
        valores.append(tipo)
    if condiciones:
        sql += " WHERE " + " AND ".join(condiciones)
    return conn.execute(sql + " ORDER BY m.fecha DESC, m.id DESC", valores).fetchall()


def vender(conn: sqlite3.Connection, carrito: dict[int, int], hoy: date | None = None,
           usuario: str = "mostrador") -> dict:
    """Registra la salida de varios productos y devuelve el total de la venta.

    Si algo falta, no se descuenta nada: primero se revisa todo el carrito.
    """
    total = 0.0
    for producto_id, cantidad in carrito.items():
        fila = productos.obtener(conn, producto_id)
        if fila is None:
            raise KeyError(f"No existe el producto {producto_id}")
        if cantidad > fila["existencias"]:
            raise ExistenciasInsuficientes(
                f"Solo hay {fila['existencias']} de {fila['nombre']} y se piden {cantidad}"
            )
        total += fila["precio"] * cantidad

    for producto_id, cantidad in carrito.items():
        salida(conn, producto_id, cantidad, "venta de mostrador", hoy, usuario)
    return {"articulos": sum(carrito.values()), "total": round(total, 2)}
