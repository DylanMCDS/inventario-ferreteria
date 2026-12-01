"""Pruebas de los puntos de entrada: main.py, main_gui.py y main_api.py."""
import runpy
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


def correr(script: str, monkeypatch, *argumentos: str) -> None:
    monkeypatch.setattr(sys, "argv", [script, *argumentos])
    runpy.run_path(str(RAIZ / script), run_name="__main__")


def test_main_consola_con_ruta(monkeypatch, tmp_path, capsys):
    respuestas = iter(["0"])
    monkeypatch.setattr("builtins.input", lambda _="": next(respuestas))
    ruta = tmp_path / "consola.db"
    correr("main.py", monkeypatch, str(ruta))
    assert ruta.exists()
    assert "Hasta luego." in capsys.readouterr().out


@pytest.mark.parametrize("error", [KeyboardInterrupt, EOFError])
def test_main_consola_ctrl_c(monkeypatch, tmp_path, capsys, error):
    def cortar(_=""):
        raise error
    monkeypatch.setattr("builtins.input", cortar)
    monkeypatch.chdir(tmp_path)                    # sin ruta: usa ferreteria.db en la carpeta actual
    correr("main.py", monkeypatch)
    assert "Hasta luego." in capsys.readouterr().out
    assert (tmp_path / "ferreteria.db").exists()


@pytest.mark.parametrize("argumentos, esperada", [((), "ferreteria.db"), (("otra.db",), "otra.db")])
def test_main_gui(monkeypatch, argumentos, esperada):
    abiertas = []
    monkeypatch.setattr("ferreteria.gui.main", abiertas.append)
    correr("main_gui.py", monkeypatch, *argumentos)
    assert abiertas == [esperada]


def test_main_api(monkeypatch, tmp_path):
    import uvicorn

    servidos = []
    monkeypatch.setenv("FERRETERIA_DB", str(tmp_path / "api.db"))
    monkeypatch.setattr(uvicorn, "run", lambda app, **opciones: servidos.append((app, opciones)))
    correr("main_api.py", monkeypatch)
    assert servidos[0][1] == {"host": "127.0.0.1", "port": 8000}
    assert (tmp_path / "api.db").exists()
