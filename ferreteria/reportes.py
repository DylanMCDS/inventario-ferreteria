"""Reportes del inventario."""
import sqlite3
from datetime import date

from ferreteria import productos


def valor_inventario(conn: sqlite3.Connection) -> dict:
    """Cuánto vale lo que hay en bodega, a costo y a precio de venta."""
    fila = conn.execute(
        """
        SELECT COALESCE(SUM(costo * existencias), 0)  AS costo,
               COALESCE(SUM(precio * existencias), 0) AS venta,
               COALESCE(SUM(existencias), 0)          AS piezas
        FROM productos
        """
    ).fetchone()
    costo, venta = round(float(fila["costo"]), 2), round(float(fila["venta"]), 2)
    return {
        "piezas": fila["piezas"],
        "costo": costo,
        "venta": venta,
        "utilidad_esperada": round(venta - costo, 2),
    }


def resumen(conn: sqlite3.Connection) -> dict:
    datos = valor_inventario(conn)
    datos.update({
        "productos": conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0],
        "proveedores": conn.execute("SELECT COUNT(*) FROM proveedores").fetchone()[0],
        "bajo_minimo": len(productos.bajo_minimo(conn)),
        "movimientos": conn.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0],
    })
    return datos


def mas_vendidos(conn: sqlite3.Connection, limite: int = 10) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT p.codigo, p.nombre, SUM(m.cantidad) AS piezas
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
        WHERE m.tipo = 'salida'
        GROUP BY p.id
        ORDER BY piezas DESC, p.nombre
        LIMIT ?
        """,
        (limite,),
    ).fetchall()


def por_categoria(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT categoria,
               COUNT(*) AS productos,
               COALESCE(SUM(existencias), 0) AS piezas,
               ROUND(COALESCE(SUM(costo * existencias), 0), 2) AS valor
        FROM productos
        GROUP BY categoria
        ORDER BY valor DESC
        """
    ).fetchall()


def sugerencia_de_compra(conn: sqlite3.Connection, producto_id: int,
                         hoy: date | None = None) -> dict:
    """Dice cuánto conviene pedir de un producto y con qué urgencia.

    Esta función está escrita a propósito con muchas ramas anidadas: es el
    punto de complejidad alta que Radon debe marcar en este repositorio.
    """
    hoy = hoy or date.today()
    fila = productos.obtener(conn, producto_id)
    if fila is None:
        return {"estado": "desconocido", "pedir": 0}

    existencias, minimo = fila["existencias"], fila["minimo"]
    salidas = conn.execute(
        "SELECT COALESCE(SUM(cantidad), 0) FROM movimientos "
        "WHERE producto_id = ? AND tipo = 'salida'", (producto_id,)
    ).fetchone()[0]
    entradas = conn.execute(
        "SELECT COALESCE(SUM(cantidad), 0) FROM movimientos "
        "WHERE producto_id = ? AND tipo = 'entrada'", (producto_id,)
    ).fetchone()[0]

    if existencias == 0:
        if salidas > 0:
            if salidas > 50:
                return {"estado": "agotado de alta rotación", "pedir": max(minimo * 3, 30)}
            if salidas > 10:
                return {"estado": "agotado", "pedir": max(minimo * 2, 15)}
            return {"estado": "agotado", "pedir": max(minimo, 5)}
        if entradas == 0:
            return {"estado": "nunca surtido", "pedir": max(minimo, 1)}
        return {"estado": "agotado sin ventas", "pedir": minimo}

    if existencias <= minimo:
        if salidas > entradas:
            return {"estado": "bajo mínimo con rotación", "pedir": max(minimo * 2 - existencias, 1)}
        if minimo == 0:
            return {"estado": "sin mínimo definido", "pedir": 0}
        return {"estado": "bajo mínimo", "pedir": minimo - existencias + 1}

    if minimo > 0 and existencias > minimo * 5:
        if salidas == 0:
            return {"estado": "sobrante sin movimiento", "pedir": 0}
        return {"estado": "sobrante", "pedir": 0}
    return {"estado": "suficiente", "pedir": 0}
