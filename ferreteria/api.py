"""API REST (FastAPI) del control de inventario.

Usa los mismos módulos que la consola y la interfaz gráfica, así que las reglas de
negocio (RN-001 a RN-007) se cumplen igual por los tres caminos.
"""
import sqlite3
import threading
from collections.abc import Iterator

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ferreteria import movimientos, productos, proveedores, reportes
from ferreteria.db import conectar

# Error del dominio -> código HTTP
ERRORES_HTTP: dict[type[Exception], int] = {
    KeyError: 404,
    productos.ClaveIncorrecta: 403,
    productos.CodigoRepetido: 409,
    productos.ProductoConMovimientos: 409,
    proveedores.ProveedorRepetido: 409,
    proveedores.ProveedorConProductos: 409,
    productos.MargenInsuficiente: 422,
    movimientos.ExistenciasInsuficientes: 422,
    movimientos.CantidadInvalida: 422,
    movimientos.MotivoVacio: 422,
}


# --- esquemas -------------------------------------------------------------
class ProductoNuevo(BaseModel):
    codigo: str
    nombre: str
    categoria: str
    costo: float
    precio: float
    unidad: str = "pieza"
    minimo: int = 0
    proveedor_id: int | None = None


class ProductoCambios(BaseModel):
    nombre: str
    categoria: str
    minimo: int = 0


class CambioPrecio(BaseModel):
    costo: float
    precio: float
    clave: str


class ProveedorNuevo(BaseModel):
    nombre: str
    contacto: str | None = None
    telefono: str | None = None


class ProveedorCambios(BaseModel):
    contacto: str | None = None
    telefono: str | None = None


class Movimiento(BaseModel):
    producto_id: int
    cantidad: int
    motivo: str = ""
    usuario: str = "mostrador"


class Ajuste(BaseModel):
    producto_id: int
    existencias: int
    motivo: str = ""
    usuario: str = "supervisor"


class Renglon(BaseModel):
    producto_id: int
    cantidad: int = Field(gt=0)


class Venta(BaseModel):
    articulos: list[Renglon]
    usuario: str = "mostrador"


def _dict(fila: sqlite3.Row | None) -> dict:
    if fila is None:
        raise KeyError("No existe el registro")
    return dict(fila)


def crear_app(ruta: str = "ferreteria.db") -> FastAPI:
    app = FastAPI(title="Control de Inventario · Ferretería", version="1.0.0")
    conn = conectar(ruta, varios_hilos=True)
    candado = threading.Lock()
    app.state.conn = conn

    def obtener_conn() -> Iterator[sqlite3.Connection]:
        with candado:
            yield conn

    for tipo, codigo in ERRORES_HTTP.items():
        def manejador(_: Request, exc: Exception, codigo: int = codigo) -> JSONResponse:
            detalle = exc.args[0] if exc.args else str(exc)
            return JSONResponse(status_code=codigo, content={"detail": detalle})

        app.add_exception_handler(tipo, manejador)

    Conn = Depends(obtener_conn)

    # --- productos --------------------------------------------------------
    @app.get("/productos")
    def listar_productos(q: str | None = None, categoria: str | None = None, c=Conn):
        filas = productos.buscar(c, q) if q else productos.listar(c, categoria)
        return [dict(f) for f in filas]

    @app.get("/productos/bajo-minimo")
    def bajo_minimo(c=Conn):
        return [dict(f) for f in productos.bajo_minimo(c)]

    @app.get("/productos/{producto_id}")
    def obtener_producto(producto_id: int, c=Conn):
        return _dict(productos.obtener(c, producto_id))

    @app.post("/productos", status_code=201)
    def crear_producto(datos: ProductoNuevo, c=Conn):
        nuevo = productos.crear(c, **datos.model_dump())
        return _dict(productos.obtener(c, nuevo))

    @app.put("/productos/{producto_id}")
    def actualizar_producto(producto_id: int, datos: ProductoCambios, c=Conn):
        productos.actualizar(c, producto_id, datos.nombre, datos.categoria, datos.minimo)
        return _dict(productos.obtener(c, producto_id))

    @app.put("/productos/{producto_id}/precio")
    def cambiar_precio(producto_id: int, datos: CambioPrecio, c=Conn):
        productos.cambiar_precio(c, producto_id, datos.costo, datos.precio, datos.clave)
        return _dict(productos.obtener(c, producto_id))

    @app.delete("/productos/{producto_id}", status_code=204)
    def eliminar_producto(producto_id: int, c=Conn):
        productos.eliminar(c, producto_id)

    # --- proveedores ------------------------------------------------------
    @app.get("/proveedores")
    def listar_proveedores(c=Conn):
        return [dict(f) for f in proveedores.listar(c)]

    @app.get("/proveedores/{proveedor_id}")
    def obtener_proveedor(proveedor_id: int, c=Conn):
        return _dict(proveedores.obtener(c, proveedor_id))

    @app.post("/proveedores", status_code=201)
    def crear_proveedor(datos: ProveedorNuevo, c=Conn):
        nuevo = proveedores.crear(c, datos.nombre, datos.contacto, datos.telefono)
        return _dict(proveedores.obtener(c, nuevo))

    @app.put("/proveedores/{proveedor_id}")
    def actualizar_proveedor(proveedor_id: int, datos: ProveedorCambios, c=Conn):
        _dict(proveedores.obtener(c, proveedor_id))
        proveedores.actualizar(c, proveedor_id, datos.contacto, datos.telefono)
        return _dict(proveedores.obtener(c, proveedor_id))

    @app.delete("/proveedores/{proveedor_id}", status_code=204)
    def eliminar_proveedor(proveedor_id: int, c=Conn):
        _dict(proveedores.obtener(c, proveedor_id))
        proveedores.eliminar(c, proveedor_id)

    # --- movimientos ------------------------------------------------------
    @app.get("/movimientos")
    def historial(producto_id: int | None = None, tipo: str | None = None, c=Conn):
        return [dict(f) for f in movimientos.historial(c, producto_id, tipo)]

    @app.post("/movimientos/entrada", status_code=201)
    def entrada(datos: Movimiento, c=Conn):
        mid = movimientos.entrada(c, datos.producto_id, datos.cantidad, datos.motivo,
                                  usuario=datos.usuario)
        return {"movimiento_id": mid, "producto": _dict(productos.obtener(c, datos.producto_id))}

    @app.post("/movimientos/salida", status_code=201)
    def salida(datos: Movimiento, c=Conn):
        mid = movimientos.salida(c, datos.producto_id, datos.cantidad, datos.motivo,
                                 usuario=datos.usuario)
        return {"movimiento_id": mid, "producto": _dict(productos.obtener(c, datos.producto_id))}

    @app.post("/movimientos/ajuste", status_code=201)
    def ajuste(datos: Ajuste, c=Conn):
        mid = movimientos.ajuste(c, datos.producto_id, datos.existencias, datos.motivo,
                                 usuario=datos.usuario)
        return {"movimiento_id": mid, "producto": _dict(productos.obtener(c, datos.producto_id))}

    @app.post("/ventas", status_code=201)
    def vender(datos: Venta, c=Conn):
        carrito: dict[int, int] = {}
        for r in datos.articulos:
            carrito[r.producto_id] = carrito.get(r.producto_id, 0) + r.cantidad
        return movimientos.vender(c, carrito, usuario=datos.usuario)

    # --- reportes ---------------------------------------------------------
    @app.get("/reportes/resumen")
    def resumen(c=Conn):
        return reportes.resumen(c)

    @app.get("/reportes/mas-vendidos")
    def mas_vendidos(limite: int = 10, c=Conn):
        return [dict(f) for f in reportes.mas_vendidos(c, limite)]

    @app.get("/reportes/por-categoria")
    def por_categoria(c=Conn):
        return [dict(f) for f in reportes.por_categoria(c)]

    return app
