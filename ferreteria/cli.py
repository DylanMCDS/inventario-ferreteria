"""Menú de consola del control de inventario."""
import sqlite3

from ferreteria import movimientos, productos, proveedores, reportes
from ferreteria.db import conectar

MENU = """
========================================
  CONTROL DE INVENTARIO · FERRETERÍA
========================================
  1) Productos
  2) Entradas y salidas
  3) Proveedores
  4) Reportes
  5) Venta de mostrador
  0) Salir
"""


def pedir(texto: str, obligatorio: bool = True) -> str:
    while True:
        valor = input(texto).strip()
        if valor or not obligatorio:
            return valor
        print("  * Este dato es obligatorio.")


def pedir_numero(texto: str, decimal: bool = False, defecto=None):
    while True:
        valor = input(texto).strip()
        if not valor and defecto is not None:
            return defecto
        try:
            return float(valor) if decimal else int(valor)
        except ValueError:
            print("  * Escribe un número.")


def fila_producto(conn: sqlite3.Connection, fila: sqlite3.Row) -> str:
    alerta = "  <-- BAJO MÍNIMO" if fila["existencias"] <= fila["minimo"] else ""
    return (f"  [{fila['id']:>3}] {fila['codigo']:<10} {fila['nombre'][:28]:<28} "
            f"{fila['existencias']:>4} {fila['unidad']:<8} ${fila['precio']:>8.2f}{alerta}")


def menu_productos(conn: sqlite3.Connection) -> None:
    while True:
        print("\n-- PRODUCTOS --\n  1) Listar  2) Alta  3) Buscar  4) Editar  "
              "5) Cambiar precio  6) Eliminar  0) Volver")
        match pedir("> "):
            case "1":
                for fila in productos.listar(conn):
                    print(fila_producto(conn, fila))
            case "2":
                try:
                    nuevo = productos.crear(
                        conn, pedir("  Código: "), pedir("  Nombre: "), pedir("  Categoría: "),
                        pedir_numero("  Costo: ", decimal=True),
                        pedir_numero("  Precio: ", decimal=True),
                        pedir("  Unidad [pieza]: ", obligatorio=False) or "pieza",
                        pedir_numero("  Mínimo [0]: ", defecto=0),
                    )
                    print(f"  Producto {nuevo} registrado.")
                except (productos.CodigoRepetido, productos.MargenInsuficiente) as exc:
                    print(f"  * {exc}")
            case "3":
                for fila in productos.buscar(conn, pedir("  Texto: ")):
                    print(fila_producto(conn, fila))
            case "4":
                try:
                    productos.actualizar(conn, pedir_numero("  Id: "), pedir("  Nombre: "),
                                         pedir("  Categoría: "), pedir_numero("  Mínimo: "))
                    print("  Producto actualizado.")
                except KeyError as exc:
                    print(f"  * {exc}")
            case "5":
                try:
                    productos.cambiar_precio(
                        conn, pedir_numero("  Id: "), pedir_numero("  Costo: ", decimal=True),
                        pedir_numero("  Precio: ", decimal=True), pedir("  Clave supervisor: ")
                    )
                    print("  Precio actualizado.")
                except (productos.ClaveIncorrecta, productos.MargenInsuficiente, KeyError) as exc:
                    print(f"  * {exc}")
            case "6":
                try:
                    productos.eliminar(conn, pedir_numero("  Id: "))
                    print("  Producto eliminado.")
                except (productos.ProductoConMovimientos, KeyError) as exc:
                    print(f"  * {exc}")
            case "0":
                return


def menu_movimientos(conn: sqlite3.Connection) -> None:
    while True:
        print("\n-- MOVIMIENTOS --\n  1) Entrada  2) Salida  3) Ajuste  4) Historial  0) Volver")
        opcion = pedir("> ")
        try:
            match opcion:
                case "1":
                    movimientos.entrada(conn, pedir_numero("  Id del producto: "),
                                        pedir_numero("  Cantidad: "), pedir("  Motivo: "))
                    print("  Entrada registrada.")
                case "2":
                    movimientos.salida(conn, pedir_numero("  Id del producto: "),
                                       pedir_numero("  Cantidad: "), pedir("  Motivo: "))
                    print("  Salida registrada.")
                case "3":
                    movimientos.ajuste(conn, pedir_numero("  Id del producto: "),
                                       pedir_numero("  Existencias contadas: "),
                                       pedir("  Motivo: "))
                    print("  Ajuste registrado.")
                case "4":
                    for fila in movimientos.historial(conn):
                        print(f"  {fila['fecha']} {fila['tipo']:<8} {fila['cantidad']:>5} "
                              f"{fila['codigo']:<10} {fila['motivo']}")
                case "0":
                    return
        except (movimientos.ExistenciasInsuficientes, movimientos.CantidadInvalida,
                movimientos.MotivoVacio, KeyError) as exc:
            print(f"  * {exc}")


def menu_proveedores(conn: sqlite3.Connection) -> None:
    while True:
        print("\n-- PROVEEDORES --\n  1) Listar  2) Alta  3) Sus productos  4) Eliminar  0) Volver")
        match pedir("> "):
            case "1":
                for fila in proveedores.listar(conn):
                    print(f"  [{fila['id']:>3}] {fila['nombre']} — {fila['contacto'] or '(sin contacto)'} "
                          f"{fila['telefono'] or ''}")
            case "2":
                try:
                    proveedores.crear(conn, pedir("  Nombre: "),
                                      pedir("  Contacto: ", obligatorio=False) or None,
                                      pedir("  Teléfono: ", obligatorio=False) or None)
                    print("  Proveedor registrado.")
                except proveedores.ProveedorRepetido as exc:
                    print(f"  * {exc}")
            case "3":
                for fila in proveedores.productos_de(conn, pedir_numero("  Id: ")):
                    print(fila_producto(conn, fila))
            case "4":
                try:
                    proveedores.eliminar(conn, pedir_numero("  Id: "))
                    print("  Proveedor eliminado.")
                except proveedores.ProveedorConProductos as exc:
                    print(f"  * {exc}")
            case "0":
                return


def menu_reportes(conn: sqlite3.Connection) -> None:
    print("\n-- RESUMEN --")
    for clave, valor in reportes.resumen(conn).items():
        etiqueta = clave.replace("_", " ").capitalize()
        print(f"  {etiqueta:<20} {valor}")

    print("\n-- BAJO MÍNIMO --")
    bajos = productos.bajo_minimo(conn)
    if not bajos:
        print("  (Todo por arriba del mínimo.)")
    for fila in bajos:
        sugerencia = reportes.sugerencia_de_compra(conn, fila["id"])
        print(f"  {fila['codigo']:<10} {fila['nombre'][:26]:<26} quedan {fila['existencias']:>4} "
              f"· {sugerencia['estado']} · pedir {sugerencia['pedir']}")

    print("\n-- POR CATEGORÍA --")
    for fila in reportes.por_categoria(conn):
        print(f"  {fila['categoria']:<18} {fila['productos']:>3} productos "
              f"{fila['piezas']:>5} piezas  ${fila['valor']:>10.2f}")

    print("\n-- MÁS VENDIDOS --")
    for fila in reportes.mas_vendidos(conn, 5):
        print(f"  {fila['piezas']:>5} {fila['codigo']:<10} {fila['nombre']}")


def menu_venta(conn: sqlite3.Connection) -> None:
    carrito: dict[int, int] = {}
    print("\n-- VENTA DE MOSTRADOR --  (deja el código vacío para cobrar)")
    while True:
        codigo = pedir("  Código: ", obligatorio=False)
        if not codigo:
            break
        fila = productos.por_codigo(conn, codigo)
        if fila is None:
            print("  * No existe ese código.")
            continue
        cantidad = pedir_numero(f"  Cantidad de {fila['nombre']} [1]: ", defecto=1)
        carrito[fila["id"]] = carrito.get(fila["id"], 0) + cantidad
        print(f"    + {cantidad} x {fila['nombre']} = ${fila['precio'] * cantidad:.2f}")

    if not carrito:
        print("  Venta cancelada.")
        return
    try:
        venta = movimientos.vender(conn, carrito)
        print(f"\n  TOTAL: ${venta['total']:.2f} por {venta['articulos']} artículos.")
    except movimientos.ExistenciasInsuficientes as exc:
        print(f"  * {exc}. No se cobró nada.")


def main(ruta: str = "ferreteria.db") -> None:
    conn = conectar(ruta)
    print(f"Base de datos: {ruta}")
    bajos = productos.bajo_minimo(conn)
    if bajos:
        print(f"Aviso: {len(bajos)} productos están en el mínimo o por debajo.")
    while True:
        print(MENU)
        match pedir("> "):
            case "1":
                menu_productos(conn)
            case "2":
                menu_movimientos(conn)
            case "3":
                menu_proveedores(conn)
            case "4":
                menu_reportes(conn)
            case "5":
                menu_venta(conn)
            case "0":
                print("Hasta luego.")
                conn.close()
                return
            case _:
                print("  * Opción no válida.")
