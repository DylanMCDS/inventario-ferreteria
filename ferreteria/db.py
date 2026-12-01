"""Conexión a SQLite y creación de las tablas de la ferretería."""
import sqlite3

ESQUEMA = """
CREATE TABLE IF NOT EXISTS proveedores (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre   TEXT NOT NULL UNIQUE,
    contacto TEXT,
    telefono TEXT
);
CREATE TABLE IF NOT EXISTS productos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo       TEXT NOT NULL UNIQUE,
    nombre       TEXT NOT NULL,
    categoria    TEXT NOT NULL,
    unidad       TEXT NOT NULL DEFAULT 'pieza',
    costo        REAL NOT NULL,
    precio       REAL NOT NULL,
    existencias  INTEGER NOT NULL DEFAULT 0,
    minimo       INTEGER NOT NULL DEFAULT 0,
    proveedor_id INTEGER REFERENCES proveedores (id)
);
CREATE TABLE IF NOT EXISTS movimientos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos (id),
    tipo        TEXT NOT NULL CHECK (tipo IN ('entrada', 'salida', 'ajuste')),
    cantidad    INTEGER NOT NULL,
    motivo      TEXT NOT NULL,
    fecha       TEXT NOT NULL,
    usuario     TEXT NOT NULL DEFAULT 'mostrador'
);
"""


def conectar(ruta: str = ":memory:", varios_hilos: bool = False) -> sqlite3.Connection:
    """Abre la base, crea las tablas si faltan y devuelve la conexión.

    `varios_hilos` permite usar la conexión desde los hilos del servidor web (API).
    """
    conn = sqlite3.connect(ruta, check_same_thread=not varios_hilos)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(ESQUEMA)
    return conn
