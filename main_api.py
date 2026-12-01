"""Punto de entrada de la API REST (FastAPI).

    uvicorn main_api:app --reload        # documentación en http://127.0.0.1:8000/docs
"""
import os

from ferreteria.api import crear_app

app = crear_app(os.environ.get("FERRETERIA_DB", "ferreteria.db"))

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
