@echo off
REM Compila el inventario a un .exe de Windows. Requiere Python 3.12 o superior.
echo === Instalando PyInstaller ===
python -m pip install --upgrade pip
python -m pip install pyinstaller

echo.
echo === Compilando InventarioFerreteria.exe ===
python -m PyInstaller --onefile --windowed --name InventarioFerreteria --paths . main_gui.py

echo.
if exist dist\InventarioFerreteria.exe (
    echo Listo: dist\InventarioFerreteria.exe
) else (
    echo Error: no se genero el .exe
)
pause
