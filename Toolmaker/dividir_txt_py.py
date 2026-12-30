"""Divide un archivo Python en archivos de texto de hasta 45.000 caracteres."""

import argparse
from pathlib import Path


def seleccionar_archivo():
    from tkinter import Tk, filedialog

    ventana = Tk()
    ventana.withdraw()
    try:
        return filedialog.askopenfilename(
            title="Selecciona un archivo Python",
            filetypes=[("Archivos Python", "*.py"), ("Todos los archivos", "*.*")],
        )
    finally:
        ventana.destroy()


def dividir(archivo, limite=45_000, destino=None):
    archivo = Path(archivo).resolve()
    if not archivo.is_file() or archivo.suffix.lower() != ".py":
        raise ValueError("Selecciona un archivo .py existente.")
    if limite < 1:
        raise ValueError("El límite debe ser mayor que cero.")

    destino = Path(destino) if destino else archivo.with_name(archivo.stem + "_txt")
    destino.mkdir(parents=True, exist_ok=False)
    partes = 0
    # newline="" conserva los saltos de línea originales.
    with archivo.open("r", encoding="utf-8", newline="") as entrada:
        while contenido := entrada.read(limite):
            partes += 1
            salida = destino / f"{archivo.stem}_parte_{partes:04d}.txt"
            with salida.open("x", encoding="utf-8", newline="") as texto:
                texto.write(contenido)
    return destino.resolve(), partes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", nargs="?", help="Ruta del archivo .py")
    parser.add_argument("--limite", type=int, default=45_000)
    parser.add_argument("--destino", help="Carpeta nueva para los archivos .txt")
    args = parser.parse_args()
    try:
        archivo = args.archivo or seleccionar_archivo()
        if not archivo:
            return
        destino, partes = dividir(archivo, args.limite, args.destino)
        print(f"Listo. {partes} archivos guardados en: {destino}")
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
