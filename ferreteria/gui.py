"""Interfaz gráfica del control de inventario (Tkinter)."""

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from ferreteria import movimientos, productos, proveedores, reportes
from ferreteria.db import conectar
from ferreteria.gui_base import (
    Aplicacion,
    Campo,
    Tabla,
    barra_busqueda,
    botonera,
    decimal,
    entero,
    id_de_opcion,
    opcion,
    pedir_datos,
    requerir,
    tarjeta,
)

COLOR = "#c0552b"
SIN_PROVEEDOR = "(sin proveedor)"
TIPOS = ("todos", "entrada", "salida", "ajuste")
ERRORES = (
    sqlite3.Error,
    KeyError,
    ValueError,
    productos.CodigoRepetido,
    productos.MargenInsuficiente,
    productos.ProductoConMovimientos,
    productos.ClaveIncorrecta,
    movimientos.ExistenciasInsuficientes,
    movimientos.CantidadInvalida,
    movimientos.MotivoVacio,
    proveedores.ProveedorRepetido,
    proveedores.ProveedorConProductos,
)


def dinero(valor: float) -> str:
    return f"${valor:,.2f}"


def opciones_productos(conn: sqlite3.Connection) -> list[str]:
    return [
        opcion(f["id"], f"{f['codigo']} · {f['nombre']} ({f['existencias']} {f['unidad']})")
        for f in productos.listar(conn)
    ]


class AppFerreteria(Aplicacion):
    def __init__(self, conn: sqlite3.Connection, ruta: str) -> None:
        super().__init__("Control de Inventario · Ferretería", f"Base de datos: {ruta}", COLOR, ERRORES)
        self.conn = conn
        self._busqueda = ""
        self.carrito: dict[int, int] = {}
        self._crear_productos()
        self._crear_movimientos()
        self._crear_venta()
        self._crear_proveedores()
        self._crear_reportes()
        self.listo()
        bajos = productos.bajo_minimo(conn)
        if bajos:
            self.estado.set(f"Aviso: {len(bajos)} productos están en el mínimo o por debajo.")

    # --- productos --------------------------------------------------------
    def _crear_productos(self) -> None:
        marco = self.pestana("Productos", self.ver_productos)
        arriba = ttk.Frame(marco)
        arriba.pack(fill="x", pady=(0, 10))
        barra_busqueda(arriba, self.buscar_productos).pack(side="left")
        botonera(
            arriba,
            [
                ("Nuevo producto", lambda: self.intentar(self.nuevo_producto)),
                ("Editar", lambda: self.intentar(self.editar_producto)),
                ("Cambiar precio", lambda: self.intentar(self.cambiar_precio)),
                ("Eliminar", lambda: self.intentar(self.eliminar_producto)),
            ],
        ).pack(side="right")
        self.tabla_productos = Tabla(
            marco,
            [
                ("id", "Id", 45),
                ("codigo", "Código", 90),
                ("nombre", "Nombre", 220),
                ("categoria", "Categoría", 110),
                ("existencias", "Existencias", 85),
                ("unidad", "Unidad", 70),
                ("minimo", "Mínimo", 65),
                ("costo", "Costo", 80),
                ("precio", "Precio", 80),
                ("proveedor", "Proveedor", 140),
            ],
        )
        self.tabla_productos.pack(fill="both", expand=True)
        self.tabla_productos.al_doble_clic(lambda: self.intentar(self.editar_producto))
        ttk.Label(
            marco,
            style="Tenue.TLabel",
            text=(
                f"En rojo: productos en el mínimo o por debajo. El precio debe superar al costo al menos "
                f"en {productos.MARGEN_MINIMO:.0%}. Cambiar precio pide la clave del supervisor."
            ),
        ).pack(anchor="w", pady=(6, 0))

    def buscar_productos(self, texto: str) -> None:
        self._busqueda = texto
        self.intentar(self.ver_productos)

    def ver_productos(self) -> str:
        nombres = {f["id"]: f["nombre"] for f in proveedores.listar(self.conn)}
        filas = productos.buscar(self.conn, self._busqueda) if self._busqueda else productos.listar(self.conn)
        self.tabla_productos.cargar(
            (
                (
                    f["id"],
                    f["codigo"],
                    f["nombre"],
                    f["categoria"],
                    f["existencias"],
                    f["unidad"],
                    f["minimo"],
                    dinero(f["costo"]),
                    dinero(f["precio"]),
                    nombres.get(f["proveedor_id"], ""),
                ),
                "alerta" if f["existencias"] <= f["minimo"] else "",
            )
            for f in filas
        )
        return f"{len(filas)} productos en la lista."

    def _opciones_proveedor(self) -> list[str]:
        return [SIN_PROVEEDOR] + [opcion(f["id"], f["nombre"]) for f in proveedores.listar(self.conn)]

    def nuevo_producto(self) -> str | None:
        datos = pedir_datos(
            self,
            "Nuevo producto",
            [
                Campo("codigo", "Código"),
                Campo("nombre", "Nombre"),
                Campo("categoria", "Categoría"),
                Campo("costo", "Costo"),
                Campo("precio", "Precio de venta"),
                Campo("unidad", "Unidad", "pieza"),
                Campo("minimo", "Mínimo para resurtir", "0"),
                Campo("proveedor", "Proveedor", SIN_PROVEEDOR, opciones=self._opciones_proveedor()),
            ],
        )
        if datos is None:
            return None
        requerir(
            datos,
            {
                "codigo": "código",
                "nombre": "nombre",
                "categoria": "categoría",
                "costo": "costo",
                "precio": "precio",
            },
        )
        proveedor = (
            None if datos["proveedor"] == SIN_PROVEEDOR else id_de_opcion(datos["proveedor"], "proveedor")
        )
        nuevo = productos.crear(
            self.conn,
            datos["codigo"],
            datos["nombre"],
            datos["categoria"],
            decimal(datos["costo"], "El costo"),
            decimal(datos["precio"], "El precio"),
            datos["unidad"] or "pieza",
            entero(datos["minimo"] or "0", "El mínimo"),
            proveedor,
        )
        self.ver_productos()
        return f"Producto {nuevo} registrado."

    def editar_producto(self) -> str | None:
        producto = productos.obtener(self.conn, self.tabla_productos.id_seleccionado())
        datos = pedir_datos(
            self,
            f"Editar {producto['codigo']}",
            [
                Campo("nombre", "Nombre", producto["nombre"]),
                Campo("categoria", "Categoría", producto["categoria"]),
                Campo("minimo", "Mínimo para resurtir", str(producto["minimo"])),
            ],
        )
        if datos is None:
            return None
        requerir(datos, {"nombre": "nombre", "categoria": "categoría"})
        productos.actualizar(
            self.conn,
            producto["id"],
            datos["nombre"],
            datos["categoria"],
            entero(datos["minimo"] or "0", "El mínimo"),
        )
        self.ver_productos()
        return f"Producto {producto['codigo']} actualizado."

    def cambiar_precio(self) -> str | None:
        producto = productos.obtener(self.conn, self.tabla_productos.id_seleccionado())
        datos = pedir_datos(
            self,
            f"Cambiar precio de {producto['codigo']}",
            [
                Campo("costo", "Costo", f"{producto['costo']:.2f}"),
                Campo("precio", "Precio de venta", f"{producto['precio']:.2f}"),
                Campo("supervisor", "Clave del supervisor", oculto=True),
            ],
        )
        if datos is None:
            return None
        productos.cambiar_precio(
            self.conn,
            producto["id"],
            decimal(datos["costo"], "El costo"),
            decimal(datos["precio"], "El precio"),
            datos["supervisor"],
        )
        self.ver_productos()
        return f"Precio de {producto['codigo']} actualizado."

    def eliminar_producto(self) -> str | None:
        producto_id = self.tabla_productos.id_seleccionado()
        if not messagebox.askyesno("Eliminar producto", f"¿Eliminar el producto {producto_id}?"):
            return None
        productos.eliminar(self.conn, producto_id)
        self.ver_productos()
        return f"Producto {producto_id} eliminado."

    # --- movimientos ------------------------------------------------------
    def _crear_movimientos(self) -> None:
        marco = self.pestana("Entradas y salidas", self.ver_movimientos)
        arriba = ttk.Frame(marco)
        arriba.pack(fill="x", pady=(0, 10))
        ttk.Label(arriba, text="Mostrar").pack(side="left", padx=(0, 6))
        self.filtro_tipo = ttk.Combobox(arriba, values=TIPOS, state="readonly", width=12)
        self.filtro_tipo.set(TIPOS[0])
        self.filtro_tipo.pack(side="left")
        self.filtro_tipo.bind("<<ComboboxSelected>>", lambda _evento: self.intentar(self.ver_movimientos))
        botonera(
            arriba,
            [
                ("Registrar entrada", lambda: self.intentar(self.registrar_entrada)),
                ("Registrar salida", lambda: self.intentar(self.registrar_salida)),
                ("Ajuste por conteo", lambda: self.intentar(self.registrar_ajuste)),
            ],
        ).pack(side="right")
        self.tabla_movimientos = Tabla(
            marco,
            [
                ("id", "Id", 45),
                ("fecha", "Fecha", 95),
                ("tipo", "Tipo", 75),
                ("codigo", "Código", 90),
                ("nombre", "Producto", 220),
                ("cantidad", "Cantidad", 75),
                ("motivo", "Motivo", 200),
                ("usuario", "Usuario", 95),
            ],
        )
        self.tabla_movimientos.pack(fill="both", expand=True)

    def ver_movimientos(self) -> str:
        tipo = self.filtro_tipo.get()
        filas = movimientos.historial(self.conn, tipo=None if tipo == TIPOS[0] else tipo)
        self.tabla_movimientos.cargar(
            (
                (
                    f["id"],
                    f["fecha"],
                    f["tipo"],
                    f["codigo"],
                    f["nombre"],
                    f["cantidad"],
                    f["motivo"],
                    f["usuario"],
                ),
                "alerta" if f["tipo"] == "ajuste" else "",
            )
            for f in filas
        )
        return f"{len(filas)} movimientos."

    def _pedir_movimiento(self, titulo: str, cantidad: str, motivo: str) -> tuple[int, int, str] | None:
        opciones = opciones_productos(self.conn)
        if not opciones:
            raise ValueError("Primero registra un producto")
        datos = pedir_datos(
            self,
            titulo,
            [
                Campo("producto", "Producto", opciones=opciones),
                Campo("cantidad", cantidad),
                Campo("motivo", "Motivo", motivo),
            ],
        )
        if datos is None:
            return None
        return (
            id_de_opcion(datos["producto"], "un producto"),
            entero(datos["cantidad"], cantidad),
            datos["motivo"],
        )

    def registrar_entrada(self) -> str | None:
        datos = self._pedir_movimiento("Entrada de mercancía", "Cantidad", "compra")
        if datos is None:
            return None
        movimientos.entrada(self.conn, *datos)
        self.ver_movimientos()
        return f"Entrada de {datos[1]} piezas registrada."

    def registrar_salida(self) -> str | None:
        datos = self._pedir_movimiento("Salida de mercancía", "Cantidad", "")
        if datos is None:
            return None
        movimientos.salida(self.conn, *datos)
        self.ver_movimientos()
        return f"Salida de {datos[1]} piezas registrada."

    def registrar_ajuste(self) -> str | None:
        datos = self._pedir_movimiento(
            "Ajuste por inventario físico", "Existencias contadas", "conteo físico"
        )
        if datos is None:
            return None
        movimientos.ajuste(self.conn, *datos)
        self.ver_movimientos()
        return f"Existencias ajustadas a {datos[1]}."

    # --- venta de mostrador -----------------------------------------------
    def _crear_venta(self) -> None:
        marco = self.pestana("Venta de mostrador", self.ver_carrito)
        arriba = ttk.Frame(marco)
        arriba.pack(fill="x", pady=(0, 10))
        ttk.Label(arriba, text="Producto").pack(side="left", padx=(0, 6))
        self.producto_venta = ttk.Combobox(
            arriba, state="readonly", width=46, postcommand=self._llenar_productos_venta
        )
        self.producto_venta.pack(side="left", padx=(0, 10))
        ttk.Label(arriba, text="Cantidad").pack(side="left", padx=(0, 6))
        self.cantidad_venta = tk.StringVar(value="1")
        ttk.Spinbox(arriba, from_=1, to=9999, textvariable=self.cantidad_venta, width=6).pack(side="left")
        ttk.Button(
            arriba,
            text="Agregar",
            style="Accion.TButton",
            command=lambda: self.intentar(self.agregar_al_carrito),
        ).pack(side="left", padx=(10, 0))
        self.tabla_carrito = Tabla(
            marco,
            [
                ("id", "Id", 45),
                ("codigo", "Código", 90),
                ("nombre", "Producto", 260),
                ("cantidad", "Cantidad", 80),
                ("precio", "Precio", 90),
                ("subtotal", "Subtotal", 100),
            ],
        )
        self.tabla_carrito.pack(fill="both", expand=True)
        abajo = ttk.Frame(marco)
        abajo.pack(fill="x", pady=(10, 0))
        botonera(
            abajo,
            [
                ("Cobrar", lambda: self.intentar(self.cobrar)),
                ("Quitar artículo", lambda: self.intentar(self.quitar_del_carrito)),
                ("Vaciar", lambda: self.intentar(self.vaciar_carrito)),
            ],
        ).pack(side="left")
        self.total = tk.StringVar(value=dinero(0))
        ttk.Label(abajo, textvariable=self.total, foreground=COLOR, font=("Segoe UI", 20, "bold")).pack(
            side="right"
        )
        ttk.Label(abajo, text="TOTAL", style="Tenue.TLabel").pack(side="right", padx=(0, 10))

    def _llenar_productos_venta(self) -> None:
        self.producto_venta["values"] = opciones_productos(self.conn)

    def ver_carrito(self) -> None:
        total, filas = 0.0, []
        for producto_id, cantidad in self.carrito.items():
            fila = productos.obtener(self.conn, producto_id)
            if fila is None:
                continue
            subtotal = fila["precio"] * cantidad
            total += subtotal
            alerta = "alerta" if cantidad > fila["existencias"] else ""
            filas.append(
                (
                    (
                        producto_id,
                        fila["codigo"],
                        fila["nombre"],
                        cantidad,
                        dinero(fila["precio"]),
                        dinero(subtotal),
                    ),
                    alerta,
                )
            )
        self.tabla_carrito.cargar(filas)
        self.total.set(dinero(total))

    def agregar_al_carrito(self) -> str:
        producto_id = id_de_opcion(self.producto_venta.get(), "un producto")
        cantidad = entero(self.cantidad_venta.get(), "La cantidad")
        if cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor que cero")
        self.carrito[producto_id] = self.carrito.get(producto_id, 0) + cantidad
        self.cantidad_venta.set("1")
        self.ver_carrito()
        return f"{len(self.carrito)} productos en el carrito."

    def quitar_del_carrito(self) -> str:
        self.carrito.pop(self.tabla_carrito.id_seleccionado(), None)
        self.ver_carrito()
        return "Artículo quitado."

    def vaciar_carrito(self) -> str:
        self.carrito.clear()
        self.ver_carrito()
        return "Carrito vacío."

    def cobrar(self) -> str:
        if not self.carrito:
            raise ValueError("El carrito está vacío")
        venta = movimientos.vender(self.conn, self.carrito)
        self.carrito.clear()
        self.ver_carrito()
        messagebox.showinfo(
            "Venta registrada", f"Total: {dinero(venta['total'])}\nArtículos: {venta['articulos']}"
        )
        return f"Venta cobrada: {dinero(venta['total'])} por {venta['articulos']} artículos."

    # --- proveedores ------------------------------------------------------
    def _crear_proveedores(self) -> None:
        marco = self.pestana("Proveedores", self.ver_proveedores)
        botonera(
            marco,
            [
                ("Nuevo proveedor", lambda: self.intentar(self.nuevo_proveedor)),
                ("Editar", lambda: self.intentar(self.editar_proveedor)),
                ("Ver sus productos", lambda: self.intentar(self.productos_del_proveedor)),
                ("Eliminar", lambda: self.intentar(self.eliminar_proveedor)),
            ],
        ).pack(anchor="e", pady=(0, 10))
        self.tabla_proveedores = Tabla(
            marco,
            [
                ("id", "Id", 45),
                ("nombre", "Nombre", 240),
                ("contacto", "Contacto", 200),
                ("telefono", "Teléfono", 130),
                ("productos", "Productos", 90),
            ],
        )
        self.tabla_proveedores.pack(fill="both", expand=True)
        self.tabla_proveedores.al_doble_clic(lambda: self.intentar(self.productos_del_proveedor))

    def ver_proveedores(self) -> str:
        filas = proveedores.listar(self.conn)
        self.tabla_proveedores.cargar(
            (
                (
                    f["id"],
                    f["nombre"],
                    f["contacto"] or "",
                    f["telefono"] or "",
                    len(proveedores.productos_de(self.conn, f["id"])),
                ),
                "",
            )
            for f in filas
        )
        return f"{len(filas)} proveedores."

    def nuevo_proveedor(self) -> str | None:
        datos = pedir_datos(
            self,
            "Nuevo proveedor",
            [
                Campo("nombre", "Nombre"),
                Campo("contacto", "Contacto (opcional)"),
                Campo("telefono", "Teléfono (opcional)"),
            ],
        )
        if datos is None:
            return None
        requerir(datos, {"nombre": "nombre"})
        proveedores.crear(self.conn, datos["nombre"], datos["contacto"] or None, datos["telefono"] or None)
        self.ver_proveedores()
        return f"Proveedor {datos['nombre']} registrado."

    def editar_proveedor(self) -> str | None:
        proveedor = proveedores.obtener(self.conn, self.tabla_proveedores.id_seleccionado())
        datos = pedir_datos(
            self,
            f"Editar {proveedor['nombre']}",
            [
                Campo("contacto", "Contacto", proveedor["contacto"] or ""),
                Campo("telefono", "Teléfono", proveedor["telefono"] or ""),
            ],
        )
        if datos is None:
            return None
        proveedores.actualizar(
            self.conn, proveedor["id"], datos["contacto"] or None, datos["telefono"] or None
        )
        self.ver_proveedores()
        return f"Proveedor {proveedor['nombre']} actualizado."

    def productos_del_proveedor(self) -> None:
        proveedor = proveedores.obtener(self.conn, self.tabla_proveedores.id_seleccionado())
        filas = proveedores.productos_de(self.conn, proveedor["id"])
        texto = "\n".join(f"{f['codigo']}  {f['nombre']}  ({f['existencias']} {f['unidad']})" for f in filas)
        messagebox.showinfo(f"Productos de {proveedor['nombre']}", texto or "No surte ningún producto.")

    def eliminar_proveedor(self) -> str | None:
        proveedor_id = self.tabla_proveedores.id_seleccionado()
        if not messagebox.askyesno("Eliminar proveedor", f"¿Eliminar el proveedor {proveedor_id}?"):
            return None
        proveedores.eliminar(self.conn, proveedor_id)
        self.ver_proveedores()
        return f"Proveedor {proveedor_id} eliminado."

    # --- reportes ---------------------------------------------------------
    def _crear_reportes(self) -> None:
        marco = self.pestana("Reportes", self.ver_reportes)
        fila_tarjetas = ttk.Frame(marco)
        fila_tarjetas.pack(fill="x", pady=(0, 12))
        self.tarjetas = {
            clave: tarjeta(fila_tarjetas, titulo)
            for clave, titulo in (
                ("productos", "Productos"),
                ("piezas", "Piezas"),
                ("costo", "Valor a costo"),
                ("venta", "Valor a venta"),
                ("utilidad_esperada", "Utilidad esperada"),
                ("bajo_minimo", "Bajo mínimo"),
            )
        }
        ttk.Label(marco, text="Resurtido sugerido", style="Seccion.TLabel").pack(anchor="w")
        self.tabla_resurtido = Tabla(
            marco,
            [
                ("codigo", "Código", 90),
                ("nombre", "Producto", 240),
                ("existencias", "Quedan", 70),
                ("minimo", "Mínimo", 70),
                ("estado", "Situación", 200),
                ("pedir", "Pedir", 70),
            ],
            alto=5,
        )
        self.tabla_resurtido.pack(fill="both", expand=True, pady=(6, 12))
        abajo = ttk.Frame(marco)
        abajo.pack(fill="both", expand=True)
        abajo.columnconfigure((0, 1), weight=1, uniform="mitad")
        abajo.rowconfigure(1, weight=1)
        for columna, titulo in enumerate(("Valor por categoría", "Más vendidos")):
            ttk.Label(abajo, text=titulo, style="Seccion.TLabel").grid(row=0, column=columna, sticky="w")
        self.tabla_categorias = Tabla(
            abajo,
            [
                ("categoria", "Categoría", 130),
                ("productos", "Productos", 75),
                ("piezas", "Piezas", 65),
                ("valor", "Valor", 95),
            ],
            alto=5,
        )
        self.tabla_categorias.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(6, 0))
        self.tabla_vendidos = Tabla(
            abajo,
            [
                ("codigo", "Código", 90),
                ("nombre", "Producto", 200),
                ("piezas", "Piezas", 70),
            ],
            alto=5,
        )
        self.tabla_vendidos.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(6, 0))

    def ver_reportes(self) -> str:
        dinero_claves = {"costo", "venta", "utilidad_esperada"}
        for clave, valor in reportes.resumen(self.conn).items():
            if clave in self.tarjetas:
                self.tarjetas[clave].set(dinero(valor) if clave in dinero_claves else str(valor))
        resurtido = []
        for fila in productos.bajo_minimo(self.conn):
            sugerencia = reportes.sugerencia_de_compra(self.conn, fila["id"])
            resurtido.append(
                (
                    (
                        fila["codigo"],
                        fila["nombre"],
                        fila["existencias"],
                        fila["minimo"],
                        sugerencia["estado"],
                        sugerencia["pedir"],
                    ),
                    "alerta",
                )
            )
        self.tabla_resurtido.cargar(resurtido)
        self.tabla_categorias.cargar(
            ((f["categoria"], f["productos"], f["piezas"], dinero(f["valor"])), "")
            for f in reportes.por_categoria(self.conn)
        )
        self.tabla_vendidos.cargar(
            ((f["codigo"], f["nombre"], f["piezas"]), "") for f in reportes.mas_vendidos(self.conn, 10)
        )
        return "Reportes al día."


def main(ruta: str = "ferreteria.db") -> None:
    conn = conectar(ruta)
    try:
        app = AppFerreteria(conn, ruta)
        app.mainloop()
    finally:
        conn.close()
