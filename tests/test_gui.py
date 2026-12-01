"""Pruebas de la interfaz gráfica.

Se abre la ventana de verdad y se presionan sus botones. Solo se reemplazan los
cuadros de diálogo (formularios y mensajes) para que no esperen a una persona.
Si el equipo no tiene pantalla (por ejemplo, un servidor sin X), se omiten.
"""
import tkinter as tk
from tkinter import ttk

import pytest

from ferreteria import gui, gui_base, movimientos, productos, proveedores
from ferreteria.db import conectar


@pytest.fixture
def dialogos(monkeypatch):
    """Respuestas que darán los formularios y registro de los mensajes mostrados."""
    estado = {"formularios": [], "confirmar": True, "mensajes": []}

    def pedir_datos(_padre, titulo, campos):
        respuesta = estado["formularios"].pop(0)
        if respuesta is None:
            return None
        datos = {c.clave: c.defecto for c in campos}
        datos.update(respuesta)
        return datos

    monkeypatch.setattr(gui, "pedir_datos", pedir_datos)
    monkeypatch.setattr(gui.messagebox, "askyesno", lambda *a, **k: estado["confirmar"])
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda t, m, **k: estado["mensajes"].append(m))
    monkeypatch.setattr(gui.messagebox, "showerror", lambda t, m, **k: estado["mensajes"].append(m))
    return estado


@pytest.fixture
def app(dialogos):
    conn = conectar()
    proveedores.crear(conn, "Truper", "Laura", "555")
    productos.crear(conn, "MAR-1", "Martillo", "Herramienta", 100, 150, minimo=5, proveedor_id=1)
    productos.crear(conn, "TOR-1", "Tornillo", "Fijación", 10, 20, minimo=2)
    movimientos.entrada(conn, 1, 5, "compra")   # justo en el mínimo
    movimientos.entrada(conn, 2, 50, "compra")
    try:
        ventana = gui.AppFerreteria(conn, ":memory:")
    except tk.TclError:
        pytest.skip("No hay pantalla disponible para abrir la ventana")
    ventana.withdraw()
    yield ventana
    ventana.destroy()
    conn.close()


def pestana(app, titulo: str) -> tk.Misc:
    for nombre in app.cuaderno.tabs():
        if app.cuaderno.tab(nombre, "text").strip() == titulo:
            app.cuaderno.select(nombre)
            app.update()
            return app.nametowidget(nombre)
    raise AssertionError(f"No hay pestaña {titulo}")


def presionar(contenedor: tk.Misc, texto: str) -> None:
    """Busca un botón por su texto dentro del contenedor y lo presiona."""
    pendientes = [contenedor]
    while pendientes:
        widget = pendientes.pop()
        if isinstance(widget, ttk.Button) and widget.cget("text") == texto:
            widget.invoke()
            return
        pendientes.extend(widget.winfo_children())
    raise AssertionError(f"No hay botón {texto}")


def elegir_primera(tabla: gui_base.Tabla) -> None:
    tabla.arbol.selection_set(tabla.arbol.get_children()[0])


def test_abre_con_aviso_de_minimo(app):
    assert "1 productos están en el mínimo" in app.estado.get()
    assert len(app.tabla_productos.arbol.get_children()) == 2


def test_productos(app, dialogos):
    marco = pestana(app, "Productos")
    dialogos["formularios"] = [
        {"codigo": "PIN-1", "nombre": "Pinzas", "categoria": "Herramienta", "costo": "50",
         "precio": "80", "proveedor": gui_base.opcion(1, "Truper")},
        {"codigo": "X-1", "nombre": "X", "categoria": "C", "costo": "100", "precio": "105"},  # RN-002
        {"codigo": "", "nombre": "", "categoria": "", "costo": "", "precio": ""},           # faltan datos
        None,                                                                                # cancelar
    ]
    for _ in range(4):
        presionar(marco, "Nuevo producto")
    assert productos.por_codigo(app.conn, "PIN-1") is not None
    assert any("no llega al mínimo" in m for m in dialogos["mensajes"])
    assert any("Faltan datos" in m for m in dialogos["mensajes"])

    presionar(marco, "Editar")                      # sin selección
    assert "Primero selecciona una fila" in dialogos["mensajes"][-1]

    elegir_primera(app.tabla_productos)
    elegido = app.tabla_productos.id_seleccionado()
    dialogos["formularios"] = [
        {"nombre": "Nuevo nombre", "minimo": "1"}, None,
        {"costo": "1", "precio": "5", "supervisor": "ferre2026"}, {"supervisor": "mala"}, None,
    ]
    presionar(marco, "Editar")
    presionar(marco, "Editar")
    assert productos.obtener(app.conn, elegido)["nombre"] == "Nuevo nombre"
    presionar(marco, "Cambiar precio")
    presionar(marco, "Cambiar precio")
    presionar(marco, "Cambiar precio")
    assert productos.obtener(app.conn, elegido)["precio"] == 5
    assert "La clave del supervisor no es correcta" in dialogos["mensajes"][-1]

    presionar(marco, "Eliminar")                    # RN-005: tiene existencias o movimientos
    assert "todavía tiene existencias" in dialogos["mensajes"][-1]
    dialogos["confirmar"] = False
    presionar(marco, "Eliminar")

    # Buscar y ver todo
    caja = next(w for w in marco.winfo_children()[0].winfo_children()[0].winfo_children()
                if isinstance(w, ttk.Entry))
    caja.insert(0, "Pinzas")
    presionar(marco, "Buscar")
    assert len(app.tabla_productos.arbol.get_children()) == 1
    presionar(marco, "Ver todo")
    assert len(app.tabla_productos.arbol.get_children()) == 3

    # Eliminar uno en ceros y sin movimientos
    dialogos["confirmar"] = True
    pid = productos.por_codigo(app.conn, "PIN-1")["id"]
    app.tabla_productos.arbol.selection_set(
        next(n for n in app.tabla_productos.arbol.get_children()
             if str(app.tabla_productos.arbol.item(n, "values")[0]) == str(pid))
    )
    presionar(marco, "Eliminar")
    assert productos.obtener(app.conn, pid) is None


def test_movimientos(app, dialogos):
    marco = pestana(app, "Entradas y salidas")
    martillo = gui_base.opcion(1, "Martillo")
    dialogos["formularios"] = [
        {"producto": martillo, "cantidad": "4", "motivo": "compra"},
        {"producto": martillo, "cantidad": "99", "motivo": "venta"},    # RN-001
        {"producto": martillo, "cantidad": "1", "motivo": ""},          # RN-006
        {"producto": martillo, "cantidad": "2", "motivo": "venta"},
        {"producto": martillo, "cantidad": "5", "motivo": "conteo"},
        None, None, None,
    ]
    presionar(marco, "Registrar entrada")
    presionar(marco, "Registrar salida")
    presionar(marco, "Registrar salida")
    presionar(marco, "Registrar salida")
    presionar(marco, "Ajuste por conteo")
    presionar(marco, "Registrar entrada")
    presionar(marco, "Registrar salida")
    presionar(marco, "Ajuste por conteo")
    assert productos.obtener(app.conn, 1)["existencias"] == 5
    assert any("Solo hay" in m for m in dialogos["mensajes"])
    assert any("motivo" in m for m in dialogos["mensajes"])

    app.filtro_tipo.set("ajuste")
    app.filtro_tipo.event_generate("<<ComboboxSelected>>")
    app.update()
    assert len(app.tabla_movimientos.arbol.get_children()) == 1


def test_movimientos_sin_productos(dialogos):
    conn = conectar()
    try:
        ventana = gui.AppFerreteria(conn, ":memory:")
    except tk.TclError:
        pytest.skip("No hay pantalla disponible para abrir la ventana")
    ventana.withdraw()
    presionar(pestana(ventana, "Entradas y salidas"), "Registrar entrada")
    assert "Primero registra un producto" in dialogos["mensajes"][-1]
    ventana.destroy()


def test_venta(app, dialogos):
    marco = pestana(app, "Venta de mostrador")
    presionar(marco, "Cobrar")                      # carrito vacío
    assert "El carrito está vacío" in dialogos["mensajes"][-1]

    app._llenar_productos_venta()
    app.producto_venta.set(app.producto_venta["values"][0])
    app.cantidad_venta.set("0")
    presionar(marco, "Agregar")
    assert "mayor que cero" in dialogos["mensajes"][-1]
    for cantidad in ("2", "1"):
        app.cantidad_venta.set(cantidad)
        presionar(marco, "Agregar")
    app.producto_venta.set(app.producto_venta["values"][1])
    app.cantidad_venta.set("99")                    # más de lo que hay: se marca en rojo
    presionar(marco, "Agregar")
    presionar(marco, "Cobrar")                      # RN-001: no se cobra
    assert any("Solo hay" in m for m in dialogos["mensajes"])

    app.tabla_carrito.arbol.selection_set(app.tabla_carrito.arbol.get_children()[-1])
    presionar(marco, "Quitar artículo")
    presionar(marco, "Cobrar")
    assert app.total.get() == "$0.00"
    assert "Venta cobrada" in app.estado.get()

    app.cantidad_venta.set("1")
    presionar(marco, "Agregar")
    presionar(marco, "Vaciar")
    assert app.carrito == {}

    app.carrito[999] = 1                            # un producto que ya no existe se ignora
    app.ver_carrito()


def test_proveedores(app, dialogos):
    marco = pestana(app, "Proveedores")
    dialogos["formularios"] = [
        {"nombre": "Urrea", "contacto": "", "telefono": ""},
        {"nombre": ""},                              # falta el nombre
        None,
    ]
    for _ in range(3):
        presionar(marco, "Nuevo proveedor")
    assert len(proveedores.listar(app.conn)) == 2

    elegir_primera(app.tabla_proveedores)            # Truper
    dialogos["formularios"] = [{"contacto": "Ana", "telefono": "777"}, None]
    presionar(marco, "Editar")
    presionar(marco, "Editar")
    assert proveedores.obtener(app.conn, 1)["contacto"] == "Ana"
    presionar(marco, "Ver sus productos")
    assert "MAR-1" in dialogos["mensajes"][-1]
    presionar(marco, "Eliminar")                    # surte productos
    assert "surte" in dialogos["mensajes"][-1]

    urrea = app.tabla_proveedores.arbol.get_children()[-1]
    app.tabla_proveedores.arbol.selection_set(urrea)
    presionar(marco, "Ver sus productos")
    assert dialogos["mensajes"][-1] == "No surte ningún producto."
    dialogos["confirmar"] = False
    presionar(marco, "Eliminar")
    dialogos["confirmar"] = True
    presionar(marco, "Eliminar")
    assert len(proveedores.listar(app.conn)) == 1


def test_reportes(app):
    pestana(app, "Reportes")
    assert app.tarjetas["productos"].get() == "2"
    assert app.tarjetas["bajo_minimo"].get() == "1"
    assert len(app.tabla_resurtido.arbol.get_children()) == 1
    assert app.estado.get() == "Reportes al día."


def test_formulario_real(app):
    """El formulario de verdad: se llena, se acepta y también se cancela."""
    campos = [gui_base.Campo("nombre", "Nombre", "Martillo"),
              gui_base.Campo("clave", "Clave", oculto=True),
              gui_base.Campo("tipo", "Tipo", opciones=["a", "b"])]

    def aceptar():
        ventana = next(w for w in app.winfo_children() if isinstance(w, gui_base.Formulario))
        ventana._variables["clave"].set(" secreta ")
        ventana._aceptar()

    app.after(50, aceptar)
    datos = gui_base.pedir_datos(app, "Prueba", campos)
    assert datos == {"nombre": "Martillo", "clave": "secreta", "tipo": ""}

    app.after(50, lambda: next(w for w in app.winfo_children()
                               if isinstance(w, gui_base.Formulario)).destroy())
    assert gui_base.pedir_datos(app, "Prueba", campos[:1]) is None


def test_ayudas_de_la_interfaz():
    assert gui_base.oscurecer("#ffffff", 0.5) == "#7f7f7f"
    assert gui_base.texto_error(KeyError("falta")) == "falta"
    assert gui_base.texto_error(ValueError("x")) == "x"
    assert gui_base.decimal("1,5", "El costo") == 1.5
    with pytest.raises(ValueError, match="debe ser un número"):
        gui_base.decimal("abc", "El costo")
    with pytest.raises(ValueError, match="entero"):
        gui_base.entero("1.5", "La cantidad")
    with pytest.raises(ValueError, match="Elige"):
        gui_base.id_de_opcion("", "un producto")
    assert gui_base.id_de_opcion(gui_base.opcion(7, "Algo"), "x") == 7
    assert gui.dinero(1234.5) == "$1,234.50"


def test_main_abre_y_cierra(monkeypatch, tmp_path):
    monkeypatch.setattr(gui.AppFerreteria, "mainloop", lambda self: self.destroy())
    try:
        gui.main(str(tmp_path / "ventana.db"))
    except tk.TclError:
        pytest.skip("No hay pantalla disponible para abrir la ventana")
    assert (tmp_path / "ventana.db").exists()
