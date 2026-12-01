"""Piezas comunes de la interfaz gráfica (Tkinter, de la biblioteca estándar).

Aquí solo hay widgets genéricos: una tabla con barra de desplazamiento, una
ventana modal para pedir datos y la ventana principal con pestañas. La lógica
de negocio sigue en los módulos del paquete; la interfaz solo los llama.
"""

import tkinter as tk
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from tkinter import messagebox, ttk

FONDO = "#f3f5f8"
TEXTO = "#1f2933"
TENUE = "#5f6b7a"
ROJO = "#b3261e"
SEPARADOR = " — "


def oscurecer(color: str, factor: float = 0.82) -> str:
    """Devuelve el mismo color hexadecimal un poco más oscuro."""
    rojo, verde, azul = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(*(int(c * factor) for c in (rojo, verde, azul)))


def aplicar_estilo(raiz: tk.Misc, color: str) -> None:
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    fuente = ("Segoe UI", 10)
    estilo.configure(".", background=FONDO, foreground=TEXTO, font=fuente)
    estilo.configure("TFrame", background=FONDO)
    estilo.configure("Tarjeta.TFrame", background="white", relief="solid", borderwidth=1)
    estilo.configure("TLabel", background=FONDO)
    estilo.configure("Tenue.TLabel", foreground=TENUE)
    estilo.configure("Seccion.TLabel", font=("Segoe UI", 11, "bold"))
    estilo.configure("TarjetaTitulo.TLabel", background="white", foreground=TENUE)
    estilo.configure(
        "TarjetaValor.TLabel", background="white", foreground=color, font=("Segoe UI", 18, "bold")
    )
    estilo.configure("Estado.TLabel", background="#e4e8ee", foreground=TENUE, padding=(10, 4))
    estilo.configure("TButton", padding=(10, 5))
    estilo.configure("Accion.TButton", background=color, foreground="white", bordercolor=color)
    estilo.map("Accion.TButton", background=[("active", oscurecer(color))])
    estilo.configure("Treeview", rowheight=26, background="white", fieldbackground="white")
    estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#e4e8ee")
    estilo.map("Treeview", background=[("selected", color)], foreground=[("selected", "white")])
    estilo.configure("TNotebook", background=FONDO, borderwidth=0)
    estilo.configure("TNotebook.Tab", padding=(16, 6))
    estilo.map("TNotebook.Tab", background=[("selected", "white")])
    estilo.configure("TLabelframe", background=FONDO)
    estilo.configure("TLabelframe.Label", background=FONDO, font=("Segoe UI", 10, "bold"))


def texto_error(exc: Exception) -> str:
    """Mensaje legible de una excepción (KeyError pone comillas de más)."""
    if isinstance(exc, KeyError) and exc.args:
        return str(exc.args[0])
    return str(exc)


def entero(texto: str, nombre: str) -> int:
    try:
        return int(texto.strip())
    except ValueError:
        raise ValueError(f"{nombre} debe ser un número entero") from None


def decimal(texto: str, nombre: str) -> float:
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{nombre} debe ser un número") from None


def requerir(datos: dict[str, str], nombres: dict[str, str]) -> None:
    """Avisa qué datos obligatorios quedaron vacíos."""
    faltan = [etiqueta for clave, etiqueta in nombres.items() if not datos.get(clave)]
    if faltan:
        raise ValueError("Faltan datos: " + ", ".join(faltan))


def opcion(identificador: int, descripcion: str) -> str:
    """Texto de una opción de lista desplegable: «12 — Descripción»."""
    return f"{identificador}{SEPARADOR}{descripcion}"


def id_de_opcion(texto: str, nombre: str) -> int:
    """Saca el id de una opción armada con `opcion`."""
    if not texto:
        raise ValueError(f"Elige {nombre}")
    return entero(texto.split(SEPARADOR, 1)[0], nombre)


class Tabla(ttk.Frame):
    """Tabla de solo lectura con encabezados y barra de desplazamiento."""

    def __init__(self, padre: tk.Misc, columnas: Sequence[tuple[str, str, int]], alto: int = 12) -> None:
        super().__init__(padre)
        claves = [c[0] for c in columnas]
        self.arbol = ttk.Treeview(self, columns=claves, show="headings", height=alto, selectmode="browse")
        for clave, titulo, ancho in columnas:
            self.arbol.heading(clave, text=titulo, anchor="w")
            self.arbol.column(clave, width=ancho, minwidth=40, anchor="w")
        barra = ttk.Scrollbar(self, orient="vertical", command=self.arbol.yview)
        self.arbol.configure(yscrollcommand=barra.set)
        self.arbol.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.arbol.tag_configure("alerta", foreground=ROJO)
        self.arbol.tag_configure("tenue", foreground=TENUE)

    def cargar(self, filas: Iterable[tuple[Sequence, str]]) -> None:
        """Reemplaza el contenido. Cada fila es (valores, etiqueta); la etiqueta puede ser "".

        Si la fila que estaba elegida sigue en la tabla, la vuelve a elegir.
        """
        anterior = self.seleccion()
        self.arbol.delete(*self.arbol.get_children())
        for valores, etiqueta in filas:
            nodo = self.arbol.insert("", "end", values=list(valores), tags=(etiqueta,) if etiqueta else ())
            if anterior and str(valores[0]) == str(anterior[0]):
                self.arbol.selection_set(nodo)

    def seleccion(self) -> list | None:
        elegidos = self.arbol.selection()
        if not elegidos:
            return None
        return list(self.arbol.item(elegidos[0], "values"))

    def id_seleccionado(self) -> int:
        """Id (primera columna) de la fila elegida; avisa si no hay ninguna."""
        fila = self.seleccion()
        if fila is None:
            raise ValueError("Primero selecciona una fila de la tabla")
        return int(fila[0])

    def al_doble_clic(self, accion: Callable[[], None]) -> None:
        self.arbol.bind("<Double-1>", lambda _evento: accion())


@dataclass
class Campo:
    """Un dato que pide el formulario."""

    clave: str
    etiqueta: str
    defecto: str = ""
    oculto: bool = False
    opciones: list[str] = field(default_factory=list)


class Formulario(tk.Toplevel):
    """Ventana modal que pide varios datos. `resultado` queda en None si se cancela."""

    def __init__(self, padre: tk.Misc, titulo: str, campos: Sequence[Campo]) -> None:
        super().__init__(padre)
        self.title(titulo)
        self.configure(background=FONDO)
        self.resizable(False, False)
        self.transient(padre.winfo_toplevel())
        self.resultado: dict[str, str] | None = None
        self._variables: dict[str, tk.StringVar] = {}

        cuerpo = ttk.Frame(self, padding=18)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text=titulo, style="Seccion.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )
        primero = None
        for fila, campo in enumerate(campos, start=1):
            entrada = self._crear_entrada(cuerpo, campo)
            ttk.Label(cuerpo, text=campo.etiqueta).grid(row=fila, column=0, sticky="w", padx=(0, 12), pady=4)
            entrada.grid(row=fila, column=1, sticky="ew", pady=4)
            primero = primero or entrada
        cuerpo.columnconfigure(1, weight=1)

        botones = ttk.Frame(cuerpo)
        botones.grid(row=len(campos) + 1, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="right")
        ttk.Button(botones, text="Aceptar", style="Accion.TButton", command=self._aceptar).pack(
            side="right", padx=(0, 8)
        )
        self.bind("<Return>", lambda _evento: self._aceptar())
        self.bind("<Escape>", lambda _evento: self.destroy())
        if primero is not None:
            primero.focus_set()
        self.grab_set()

    def _crear_entrada(self, padre: tk.Misc, campo: Campo) -> ttk.Widget:
        variable = tk.StringVar(value=campo.defecto)
        self._variables[campo.clave] = variable
        if campo.opciones:
            return ttk.Combobox(
                padre, textvariable=variable, values=campo.opciones, state="readonly", width=38
            )
        return ttk.Entry(padre, textvariable=variable, width=40, show="•" if campo.oculto else "")

    def _aceptar(self) -> None:
        self.resultado = {clave: var.get().strip() for clave, var in self._variables.items()}
        self.destroy()


def pedir_datos(padre: tk.Misc, titulo: str, campos: Sequence[Campo]) -> dict[str, str] | None:
    ventana = Formulario(padre, titulo, campos)
    padre.wait_window(ventana)
    return ventana.resultado


def tarjeta(padre: tk.Misc, titulo: str) -> tk.StringVar:
    """Recuadro con un número grande; devuelve la variable que lo muestra."""
    marco = ttk.Frame(padre, style="Tarjeta.TFrame", padding=(14, 10))
    marco.pack(side="left", fill="x", expand=True, padx=4)
    valor = tk.StringVar(value="—")
    ttk.Label(marco, text=titulo, style="TarjetaTitulo.TLabel").pack(anchor="w")
    ttk.Label(marco, textvariable=valor, style="TarjetaValor.TLabel").pack(anchor="w")
    return valor


def botonera(padre: tk.Misc, botones: Sequence[tuple[str, Callable[[], None]]]) -> ttk.Frame:
    """Fila de botones; el primero va resaltado."""
    marco = ttk.Frame(padre)
    for indice, (texto, accion) in enumerate(botones):
        estilo = "Accion.TButton" if indice == 0 else "TButton"
        ttk.Button(marco, text=texto, style=estilo, command=accion).pack(side="left", padx=(0, 6))
    return marco


def barra_busqueda(padre: tk.Misc, al_buscar: Callable[[str], None]) -> ttk.Frame:
    """Caja de búsqueda con botones Buscar y Ver todo."""
    marco = ttk.Frame(padre)
    texto = tk.StringVar()
    entrada = ttk.Entry(marco, textvariable=texto, width=34)
    entrada.pack(side="left", padx=(0, 6))
    entrada.bind("<Return>", lambda _evento: al_buscar(texto.get().strip()))
    ttk.Button(marco, text="Buscar", command=lambda: al_buscar(texto.get().strip())).pack(side="left")

    def ver_todo() -> None:
        texto.set("")
        al_buscar("")

    ttk.Button(marco, text="Ver todo", command=ver_todo).pack(side="left", padx=(6, 0))
    return marco


class Aplicacion(tk.Tk):
    """Ventana principal: encabezado de color, pestañas y barra de estado."""

    def __init__(self, titulo: str, subtitulo: str, color: str, errores: tuple[type[Exception], ...]) -> None:
        super().__init__()
        self.title(titulo)
        self.geometry("1080x680")
        self.minsize(860, 540)
        self.configure(background=FONDO)
        aplicar_estilo(self, color)
        self._errores = errores
        self._refrescos: dict[str, Callable[[], None]] = {}

        encabezado = tk.Frame(self, background=color, padx=18, pady=12)
        encabezado.pack(fill="x")
        tk.Label(
            encabezado, text=titulo, background=color, foreground="white", font=("Segoe UI", 17, "bold")
        ).pack(anchor="w")
        self.subtitulo = tk.StringVar(value=subtitulo)
        tk.Label(
            encabezado,
            textvariable=self.subtitulo,
            background=color,
            foreground="#e8eef6",
            font=("Segoe UI", 10),
        ).pack(anchor="w")

        self.estado = tk.StringVar(value="Listo.")
        ttk.Label(self, textvariable=self.estado, style="Estado.TLabel").pack(side="bottom", fill="x")
        self.cuaderno = ttk.Notebook(self)
        self.cuaderno.pack(fill="both", expand=True, padx=12, pady=10)

    def listo(self) -> None:
        """Se llama al terminar de armar las pestañas: refresca la que se ve."""
        self.cuaderno.bind("<<NotebookTabChanged>>", lambda _evento: self.refrescar_actual())
        self.refrescar_actual()

    def pestana(self, titulo: str, refrescar: Callable[[], None]) -> ttk.Frame:
        marco = ttk.Frame(self.cuaderno, padding=12)
        self.cuaderno.add(marco, text=f"  {titulo}  ")
        self._refrescos[str(marco)] = refrescar
        return marco

    def refrescar_actual(self) -> None:
        actual = self.cuaderno.select()
        if actual in self._refrescos:
            self.intentar(self._refrescos[actual])

    def intentar(self, accion: Callable[[], str | None], padre: tk.Misc | None = None) -> None:
        """Corre una acción; si falla por una regla de negocio, avisa en una ventana."""
        try:
            mensaje = accion()
        except self._errores as exc:
            messagebox.showerror("No se pudo completar", texto_error(exc), parent=padre or self)
            return
        if mensaje:
            self.estado.set(mensaje)
