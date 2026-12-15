# Control de Inventario · Ferretería

Control de inventario de una ferretería en **Python puro** (solo biblioteca estándar: `sqlite3`,
`datetime`). Maneja el catálogo de productos, los proveedores, las entradas, salidas y ajustes, la
venta de mostrador y los reportes de resurtido, desde una interfaz gráfica (Tkinter), un menú de consola
o una **API REST con FastAPI**.

Es uno de los tres repositorios de prueba de **IA VOY**: su código y sus reglas de negocio están
hechos para que el analizador tenga algo real que revisar.

## Qué hace

| Módulo | Qué contiene |
|---|---|
| `ferreteria/db.py` | SQLite y el esquema (proveedores, productos, movimientos) |
| `ferreteria/productos.py` | Alta, búsqueda, edición, repricing con clave y baja de productos |
| `ferreteria/proveedores.py` | Alta, consulta, edición y baja de proveedores |
| `ferreteria/movimientos.py` | Entradas, salidas, ajustes por inventario físico y venta de mostrador |
| `ferreteria/reportes.py` | Valor del inventario, más vendidos, por categoría y sugerencia de compra |
| `ferreteria/cli.py` | Menú de consola |
| `ferreteria/gui.py` | Interfaz gráfica con Tkinter (la que abre el `.exe`) |
| `ferreteria/api.py` | API REST con FastAPI (mismas reglas de negocio que la GUI y la consola) |
| `ferreteria/gui_base.py` | Piezas comunes de la interfaz: tablas, formularios y ventana con pestañas |

## Cómo se usa

```bash
pip install -r requirements.txt    # FastAPI, uvicorn, pytest y httpx
python main_gui.py                 # abre la interfaz gráfica con ferreteria.db
python main.py                     # abre el menú con ferreteria.db
uvicorn main_api:app --reload      # API REST; documentación en http://127.0.0.1:8000/docs
pytest --cov                       # 71 pruebas, cobertura ~98 % (mínimo exigido: 60 %)
```

La venta de mostrador revisa primero todo el carrito: si falta existencia de un artículo, no
descuenta nada y no cobra.

## Reglas de negocio

Las reglas están en `reglas_negocio.pdf` (en orden numérico) y en `reglas_negocio_crud.docx` (ordenadas por operación del CRUD), ambos en lenguaje natural.

| Regla | Qué dice | Cómo se verifica | Resultado esperado en IA VOY |
|---|---|---|---|
| RN-001 | El inventario nunca queda en negativo | Pruebas `@pytest.mark.regla("RN-001")` | Cumple |
| RN-002 | El precio deja al menos 10% sobre el costo | Pruebas `@pytest.mark.regla("RN-002")` | Cumple |
| RN-003 | Consultas SQL parametrizadas | Patrón `prohibido` en `ferreteria/` | **No cumple**: `productos.buscar` usa un f-string (a propósito) |
| RN-004 | Aviso al llegar al mínimo | Prueba `@pytest.mark.regla("RN-004")` | Cumple |
| RN-005 | No se elimina un producto con existencias o movimientos | Pruebas `@pytest.mark.regla("RN-005")` | Cumple |
| RN-006 | Todo movimiento queda registrado | Pruebas `@pytest.mark.regla("RN-006")` | Cumple |
| RN-007 | El código del producto es único | Pruebas `@pytest.mark.regla("RN-007")` | Cumple |
| RN-008 | Sin contraseñas escritas en el código | Patrón `prohibido` en `ferreteria/` | **No cumple**: `CLAVE_SUPERVISOR` está en el código (a propósito) |

## Hallazgos puestos a propósito

Para comprobar que IA VOY los detecta y señala el archivo y la línea:

| Dónde | Qué hay | Quién debe marcarlo |
|---|---|---|
| `ferreteria/productos.py` → `buscar` | Consulta SQL armada con un f-string | Bandit (B608) y la regla RN-003 |
| `ferreteria/productos.py` → `CLAVE_SUPERVISOR` | Contraseña escrita en el código | **Solo la regla RN-008** |
| `ferreteria/reportes.py` → `sugerencia_de_compra` | Función con muchas ramas anidadas | Radon (complejidad C) |

El caso de `CLAVE_SUPERVISOR` es a propósito el más interesante: Bandit **no** lo marca, porque su
regla B105 busca nombres en inglés (`password`, `secret`, `token`) y este está en español. Así se
comprueba que el motor de reglas de negocio de IA VOY encuentra lo que los analizadores genéricos
dejan pasar.

El resto del código pasa limpio en Ruff con la configuración de `pyproject.toml` (reglas E, F, I,
UP, B, SIM, C4, RET y DTZ). Los menús de `cli.py` también salen con complejidad C en Radon: son
`match` largos con una opción por entrada del menú, no hay nada raro ahí.

## Compilar el .exe

- **En GitHub**: el workflow `.github/workflows/build-exe.yml` compila el `.exe` en Windows en cada
  push a `main` y lo deja como artefacto descargable.
- **En tu PC con Windows**: `build_exe.bat` deja `dist\InventarioFerreteria.exe`.

El `.exe` abre la interfaz gráfica (sin ventana de consola) y guarda los datos en `ferreteria.db`,
en la carpeta desde donde se ejecuta. El menú de consola sigue disponible con `python main.py`.

El `.exe` no se puede generar desde Linux ni macOS: PyInstaller compila solo para el sistema donde
corre.
