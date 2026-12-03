"""Impone la versión de impresión en pliegos A3 para encuadernar en cuadernillo.

Toma impresion.pdf (una página de 195 x 290 mm por hoja, en orden) y genera
impresion-A3.pdf: hojas A3 apaisadas (420 x 297 mm) con dos páginas lado a
lado, listas para imprimir a doble faz, doblar al medio y abrochar.

Orden de cuadernillo (ejemplo con 16 páginas):
    hoja 1  frente: 16 | 1    dorso: 2 | 15
    hoja 2  frente: 14 | 3    dorso: 4 | 13
    ...
El total se completa con páginas en blanco al final hasta un múltiplo de 4.

Las páginas se apoyan sin escalar: el pliego abierto (390 x 290 mm) queda
centrado en el A3 y el resto de la hoja (15 mm a los lados y 3,5 mm arriba
y abajo) queda en blanco para el refilado.

Uso (desde la raíz del repositorio):
    python3 scripts/imposicion/imponer_a3.py [entrada.pdf] [salida.pdf]
    python3 scripts/imposicion/imponer_a3.py --lineas

Con --lineas genera además impresion-A3-lineas.pdf: igual al anterior,
pero con líneas finas en el corte (donde se refila el A3 para que quede de
195 x 290 mm) y una línea de puntos en el doblez. Sirve para revisar.
Requiere pypdf (pip install pypdf).
"""

import io
import sys

from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.generic import DecodedStreamObject, NameObject

MM = 72 / 25.4  # puntos por milímetro

A3_ANCHO, A3_ALTO = 420 * MM, 297 * MM  # A3 apaisado
PAG_ANCHO, PAG_ALTO = 195 * MM, 290 * MM  # página terminada
TOLERANCIA = 0.5 * MM


def orden_cuadernillo(total):
    """Devuelve, por cada cara de hoja, el par (izquierda, derecha) de números
    de página (desde 1). total tiene que ser múltiplo de 4."""
    caras = []
    for i in range(total // 4):
        caras.append((total - 2 * i, 2 * i + 1))  # frente
        caras.append((2 * i + 2, total - 2 * i - 1))  # dorso
    return caras


def hoja_de_lineas(margen_x, margen_y):
    """Devuelve una hoja A3 transparente con las líneas de corte (de lado a
    lado de la hoja) y la del doblez (de puntos, solo dentro del pliego)."""
    x1, x2 = margen_x, A3_ANCHO - margen_x
    y1, y2 = margen_y, A3_ALTO - margen_y
    medio = A3_ANCHO / 2
    ops = [
        "q 0.3 w 0 0 0 RG",
        f"{x1:.3f} 0 m {x1:.3f} {A3_ALTO:.3f} l S",
        f"{x2:.3f} 0 m {x2:.3f} {A3_ALTO:.3f} l S",
        f"0 {y1:.3f} m {A3_ANCHO:.3f} {y1:.3f} l S",
        f"0 {y2:.3f} m {A3_ANCHO:.3f} {y2:.3f} l S",
        f"[3 3] 0 d {medio:.3f} {y1:.3f} m {medio:.3f} {y2:.3f} l S",
        "Q",
    ]
    aux = PdfWriter()
    hoja = aux.add_blank_page(width=A3_ANCHO, height=A3_ALTO)
    trazo = DecodedStreamObject()
    trazo.set_data("\n".join(ops).encode())
    hoja[NameObject("/Contents")] = aux._add_object(trazo)
    buffer = io.BytesIO()
    aux.write(buffer)
    return PdfReader(buffer).pages[0]


def imponer(paginas, salida, lineas=None):
    total = len(paginas)
    total_con_blancas = -(-total // 4) * 4  # redondea hacia arriba a múltiplo de 4

    margen_x = (A3_ANCHO - 2 * PAG_ANCHO) / 2
    margen_y = (A3_ALTO - PAG_ALTO) / 2

    escritor = PdfWriter()
    for izq, der in orden_cuadernillo(total_con_blancas):
        cara = PageObject.create_blank_page(width=A3_ANCHO, height=A3_ALTO)
        for num, x in ((izq, margen_x), (der, margen_x + PAG_ANCHO)):
            if num > total:
                continue  # página en blanco de relleno
            pag = paginas[num - 1]
            # se ignora /Rotate a propósito: en las páginas apaisadas
            # (pdflscape) el contenido ya está girado en la hoja vertical,
            # que es como se imprime en un libro
            caja = pag.mediabox
            t = Transformation().translate(x - float(caja.left), margen_y - float(caja.bottom))
            cara.merge_transformed_page(pag, t, over=True, expand=False)
        if lineas is not None:
            cara.merge_page(lineas, over=True)
        escritor.add_page(cara)

    escritor.compress_identical_objects()
    with open(salida, "wb") as f:
        escritor.write(f)

    hojas = total_con_blancas // 4
    print(
        f"{salida}: {total} páginas + {total_con_blancas - total} en blanco = "
        f"{total_con_blancas} páginas, {hojas} hojas A3 ({hojas * 2} caras)."
    )


def main():
    args = [a for a in sys.argv[1:] if a != "--lineas"]
    con_lineas = "--lineas" in sys.argv[1:]
    entrada = args[0] if len(args) > 0 else "impresion.pdf"
    salida = args[1] if len(args) > 1 else "impresion-A3.pdf"

    paginas = PdfReader(entrada).pages
    for n, pag in enumerate(paginas, 1):
        ancho, alto = float(pag.mediabox.width), float(pag.mediabox.height)
        if abs(ancho - PAG_ANCHO) > TOLERANCIA or abs(alto - PAG_ALTO) > TOLERANCIA:
            sys.exit(
                f"La página {n} mide {ancho / MM:.1f} x {alto / MM:.1f} mm; "
                "se esperaba 195 x 290 mm. ¿Es el PDF de impresion.tex?"
            )

    imponer(paginas, salida)
    if con_lineas:
        base = salida[:-4] if salida.lower().endswith(".pdf") else salida
        margen_x = (A3_ANCHO - 2 * PAG_ANCHO) / 2
        margen_y = (A3_ALTO - PAG_ALTO) / 2
        imponer(paginas, base + "-lineas.pdf", hoja_de_lineas(margen_x, margen_y))


if __name__ == "__main__":
    main()
