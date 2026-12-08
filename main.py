"""Genera el reporte de estado de Savings Plans y Reserved Instances.

Lee los CSV de entrada, completa los precios desde el catálogo, calcula
costos y ahorros, valida los datos y muestra el resultado en consola y
en un archivo Excel.

Uso:
    python main.py
    python main.py --fecha 2026-12-31 --salida output/diciembre.xlsx
"""

import argparse
import sys

import pandas as pd

from savings.calculator import (
    calcular_reservas,
    calcular_savings_plans,
    resumir_por_empresa,
    separar_oportunidades,
)
from savings.loader import (
    ErrorDeDatos,
    cargar_catalogo_precios,
    cargar_reservas,
    cargar_savings_plans,
)
from savings.pricing import completar_precios
from savings.report import (
    ErrorDeExportacion,
    exportar_excel,
    mostrar_en_consola,
)
from savings.validator import validar_reservas, validar_savings_plans


def leer_argumentos():
    """Define y lee los argumentos de la línea de comandos.

    Returns:
        Namespace con las rutas de entrada, la ruta de salida y la fecha
        de referencia.
    """
    parser = argparse.ArgumentParser(
        description="Reporte de estado de Savings Plans y Reserved "
                    "Instances de AWS.",
    )
    parser.add_argument(
        "--savings-plans", default="data/savings_plans.csv",
        help="CSV de Savings Plans (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--reservas", default="data/reserved_instances.csv",
        help="CSV de Reserved Instances (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--precios", default="data/catalogo_precios.csv",
        help="CSV con el catálogo de precios (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--salida", default="output/reporte_sp_ri.xlsx",
        help="Archivo Excel a generar (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--fecha", type=pd.Timestamp, default=pd.Timestamp.today().normalize(),
        help="Fecha de referencia para vencimientos, AAAA-MM-DD "
             "(por defecto: hoy)",
    )
    return parser.parse_args()


def generar_reporte(argumentos):
    """Ejecuta el proceso completo de carga, cálculo, validación y salida.

    Args:
        argumentos: Namespace devuelto por leer_argumentos.

    Raises:
        ErrorDeDatos: Si algún archivo de entrada es inválido.
        ErrorDeExportacion: Si no se puede escribir el Excel.
    """
    catalogo = cargar_catalogo_precios(argumentos.precios)
    savings_plans = calcular_savings_plans(
        cargar_savings_plans(argumentos.savings_plans), argumentos.fecha
    )
    reservas = calcular_reservas(
        completar_precios(cargar_reservas(argumentos.reservas), catalogo),
        argumentos.fecha,
    )
    compradas, oportunidades = separar_oportunidades(reservas)
    resumen = resumir_por_empresa(savings_plans, compradas)
    observaciones = pd.concat(
        [validar_savings_plans(savings_plans), validar_reservas(reservas)],
        ignore_index=True,
    )

    resultados = (resumen, savings_plans, compradas, oportunidades,
                  observaciones)
    mostrar_en_consola(*resultados)
    exportar_excel(argumentos.salida, *resultados)
    print(f"Reporte exportado en: {argumentos.salida}")


def main():
    """Punto de entrada: genera el reporte y maneja los errores esperados."""
    argumentos = leer_argumentos()
    try:
        generar_reporte(argumentos)
    except (ErrorDeDatos, ErrorDeExportacion) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
