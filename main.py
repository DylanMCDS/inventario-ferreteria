"""Punto de entrada del control de inventario (también para el .exe)."""
import sys

from ferreteria.cli import main

if __name__ == "__main__":
    ruta = sys.argv[1] if len(sys.argv) > 1 else "ferreteria.db"
    try:
        main(ruta)
    except (KeyboardInterrupt, EOFError):
        print("\nHasta luego.")
