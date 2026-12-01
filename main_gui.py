"""Punto de entrada de la interfaz gráfica (también para el .exe)."""

import sys

from ferreteria.gui import main

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ferreteria.db")
