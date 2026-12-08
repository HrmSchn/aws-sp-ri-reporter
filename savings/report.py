"""Presentación de los resultados en consola y exportación a Excel.

Los nombres de columna internos (por ejemplo "ahorro_mensual") se
traducen a encabezados legibles con el diccionario ENCABEZADOS. Los
montos se muestran en consola con formato argentino (1.234,56).
"""

from pathlib import Path

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from rich.console import Console
from rich.table import Table

from savings.calculator import (
    VENCIMIENTO_OK,
    VENCIMIENTO_PROXIMO,
    VENCIMIENTO_VENCIDO,
)
from savings.validator import NIVEL_AVISO, NIVEL_ERROR

ENCABEZADOS = {
    "cuenta": "Cuenta",
    "empresa": "Empresa",
    "ambiente": "Ambiente",
    "nombre_reserva": "Nombre de la reserva",
    "nombre_instancia": "Nombre de la instancia",
    "tipo_sp": "Tipo de SP",
    "fecha_inicio": "Fecha de inicio",
    "fecha_fin": "Fecha de fin",
    "vencimiento": "Vencimiento",
    "estado": "Estado",
    "servicio": "Recurso AWS",
    "tipo_instancia": "Tipo de instancia",
    "motor": "Motor",
    "edicion": "Edición",
    "licencia": "Licencia",
    "multi_az": "Multi-AZ",
    "cantidad": "Cantidad",
    "plazo_anios": "Plazo (años)",
    "pago": "Pago",
    "upfront": "Upfront",
    "commit_hora": "Commit (USD/h)",
    "precio_on_demand_hora": "On-Demand (USD/h)",
    "precio_reservado_hora": "Reservado (USD/h)",
    "costo_sin_plan_mensual": "Costo sin plan / mes",
    "costo_con_plan_mensual": "Costo con plan / mes",
    "ahorro_mensual": "Ahorro / mes",
    "ahorro_anual": "Ahorro / año",
    "porcentaje_ahorro": "% ahorro",
    "owner": "Owner",
    "comprador": "Comprador",
    "nivel": "Nivel",
    "origen": "Origen",
    "referencia": "Referencia",
    "mensaje": "Mensaje",
}

COLUMNAS_MONEDA = {
    "upfront",
    "costo_sin_plan_mensual",
    "costo_con_plan_mensual",
    "ahorro_mensual",
    "ahorro_anual",
}
COLUMNAS_PRECIO_HORA = {
    "commit_hora",
    "precio_on_demand_hora",
    "precio_reservado_hora",
}
COLUMNAS_PORCENTAJE = {"porcentaje_ahorro"}
COLUMNAS_FECHA = {"fecha_inicio", "fecha_fin"}
COLUMNAS_NUMERICAS = (
    COLUMNAS_MONEDA | COLUMNAS_PRECIO_HORA | COLUMNAS_PORCENTAJE
    | {"cantidad", "plazo_anios"}
)

COLUMNAS_RESUMEN = [
    "empresa",
    "costo_sin_plan_mensual",
    "costo_con_plan_mensual",
    "ahorro_mensual",
    "ahorro_anual",
    "porcentaje_ahorro",
]
COLUMNAS_SAVINGS_PLANS = [
    "cuenta", "empresa", "tipo_sp", "fecha_inicio", "fecha_fin",
    "vencimiento", "plazo_anios", "pago", "upfront", "commit_hora",
    "costo_sin_plan_mensual", "costo_con_plan_mensual", "ahorro_mensual",
    "ahorro_anual", "porcentaje_ahorro", "owner", "comprador",
]
COLUMNAS_RESERVAS = [
    "cuenta", "empresa", "ambiente", "nombre_reserva", "nombre_instancia",
    "fecha_inicio", "fecha_fin", "vencimiento", "estado", "servicio",
    "tipo_instancia", "motor", "edicion", "licencia", "multi_az",
    "cantidad", "plazo_anios", "pago", "upfront", "precio_on_demand_hora",
    "precio_reservado_hora", "costo_sin_plan_mensual",
    "costo_con_plan_mensual", "ahorro_mensual", "ahorro_anual",
    "porcentaje_ahorro", "owner",
]
COLUMNAS_OPORTUNIDADES = [
    "cuenta", "empresa", "ambiente", "nombre_reserva", "servicio",
    "tipo_instancia", "motor", "multi_az", "cantidad", "plazo_anios",
    "pago", "precio_on_demand_hora", "precio_reservado_hora",
    "costo_sin_plan_mensual", "costo_con_plan_mensual", "ahorro_mensual",
    "ahorro_anual", "porcentaje_ahorro", "owner",
]
COLUMNAS_VALIDACIONES = ["nivel", "origen", "cuenta", "referencia", "mensaje"]

COLUMNAS_CONSOLA_SAVINGS_PLANS = [
    "cuenta", "empresa", "vencimiento", "costo_sin_plan_mensual",
    "costo_con_plan_mensual", "ahorro_mensual", "ahorro_anual",
    "porcentaje_ahorro",
]
COLUMNAS_CONSOLA_RESERVAS = [
    "cuenta", "tipo_instancia", "cantidad", "vencimiento",
    "costo_sin_plan_mensual", "costo_con_plan_mensual", "ahorro_mensual",
    "ahorro_anual", "porcentaje_ahorro",
]
COLUMNAS_CONSOLA_OPORTUNIDADES = [
    "cuenta", "ambiente", "tipo_instancia", "cantidad",
    "costo_sin_plan_mensual", "costo_con_plan_mensual", "ahorro_mensual",
    "ahorro_anual", "porcentaje_ahorro",
]

COLORES = {
    VENCIMIENTO_OK: "green",
    VENCIMIENTO_PROXIMO: "yellow",
    VENCIMIENTO_VENCIDO: "red",
    NIVEL_AVISO: "yellow",
    NIVEL_ERROR: "red",
}

FORMATO_EXCEL_MONEDA = "#,##0.00"
FORMATO_EXCEL_PRECIO_HORA = "0.000"
FORMATO_EXCEL_PORCENTAJE = '0.0"%"'
FORMATO_EXCEL_FECHA = "DD/MM/YYYY"
FUENTE_ENCABEZADO = Font(bold=True, color="FFFFFF")
RELLENO_ENCABEZADO = PatternFill("solid", fgColor="2F5597")
ANCHO_MAXIMO_COLUMNA = 60


class ErrorDeExportacion(Exception):
    """Error al escribir el archivo de reporte."""


def mostrar_en_consola(resumen, savings_plans, reservas, oportunidades,
                       observaciones):
    """Muestra el reporte completo en la consola con tablas de colores.

    Args:
        resumen: DataFrame devuelto por calculator.resumir_por_empresa.
        savings_plans: Savings Plans calculados.
        reservas: Reservas compradas, calculadas.
        oportunidades: Reservas no compradas, calculadas.
        observaciones: Observaciones de las validaciones.
    """
    consola = Console()
    tablas = [
        ("Resumen por empresa", resumen, COLUMNAS_RESUMEN),
        ("Savings Plans", savings_plans, COLUMNAS_CONSOLA_SAVINGS_PLANS),
        ("Reserved Instances", reservas, COLUMNAS_CONSOLA_RESERVAS),
        ("Oportunidades de reserva", oportunidades,
         COLUMNAS_CONSOLA_OPORTUNIDADES),
        ("Validaciones", observaciones, COLUMNAS_VALIDACIONES),
    ]
    for titulo, datos, columnas in tablas:
        if datos.empty:
            consola.print(f"[bold]{titulo}:[/] sin datos.\n")
            continue
        consola.print(_crear_tabla(titulo, datos, columnas))
        consola.print()


def exportar_excel(ruta, resumen, savings_plans, reservas, oportunidades,
                   observaciones):
    """Exporta el reporte a un archivo Excel con una hoja por sección.

    Args:
        ruta: Ruta del archivo .xlsx a generar. Si la carpeta no existe,
            se crea.
        resumen: DataFrame devuelto por calculator.resumir_por_empresa.
        savings_plans: Savings Plans calculados.
        reservas: Reservas compradas, calculadas.
        oportunidades: Reservas no compradas, calculadas.
        observaciones: Observaciones de las validaciones.

    Raises:
        ErrorDeExportacion: Si no se puede escribir el archivo, por
            ejemplo porque está abierto en Excel.
    """
    hojas = {
        "Resumen": (resumen, COLUMNAS_RESUMEN),
        "Savings Plans": (savings_plans, COLUMNAS_SAVINGS_PLANS),
        "Reserved Instances": (reservas, COLUMNAS_RESERVAS),
        "Oportunidades": (oportunidades, COLUMNAS_OPORTUNIDADES),
        "Validaciones": (observaciones, COLUMNAS_VALIDACIONES),
    }
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        with pd.ExcelWriter(ruta, engine="openpyxl") as escritor:
            for nombre_hoja, (datos, columnas) in hojas.items():
                tabla = datos[columnas].rename(columns=ENCABEZADOS)
                tabla.to_excel(escritor, sheet_name=nombre_hoja, index=False)
                _dar_formato_a_hoja(escritor.sheets[nombre_hoja], columnas)
    except PermissionError:
        raise ErrorDeExportacion(
            f"No se pudo escribir {ruta}. ¿Está abierto en Excel?"
        ) from None


def formatear_numero(valor, decimales):
    """Formatea un número con separadores argentinos (1.234,56).

    Args:
        valor: Número a formatear.
        decimales: Cantidad de decimales a mostrar.

    Returns:
        El número como texto con punto de miles y coma decimal.
    """
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _crear_tabla(titulo, datos, columnas):
    """Arma una tabla de rich con las columnas indicadas."""
    tabla = Table(title=titulo, header_style="bold cyan")
    for columna in columnas:
        alineacion = "right" if columna in COLUMNAS_NUMERICAS else "left"
        tabla.add_column(ENCABEZADOS[columna], justify=alineacion)
    for fila in datos[columnas].itertuples(index=False):
        celdas = [
            _formatear_para_consola(columna, valor)
            for columna, valor in zip(columnas, fila)
        ]
        tabla.add_row(*celdas)
    return tabla


def _formatear_para_consola(columna, valor):
    """Convierte un valor en texto según el tipo de columna."""
    if pd.isna(valor):
        return "-"
    if columna in COLUMNAS_MONEDA:
        return f"$ {formatear_numero(valor, 2)}"
    if columna in COLUMNAS_PRECIO_HORA:
        return formatear_numero(valor, 3)
    if columna in COLUMNAS_PORCENTAJE:
        return f"{formatear_numero(valor, 1)} %"
    if columna in COLUMNAS_FECHA:
        return valor.strftime("%d/%m/%Y")
    if valor in COLORES:
        return f"[{COLORES[valor]}]{valor}[/]"
    return str(valor)


def _dar_formato_a_hoja(hoja, columnas):
    """Aplica estilo al encabezado, anchos y formatos numéricos."""
    for celda in hoja[1]:
        celda.font = FUENTE_ENCABEZADO
        celda.fill = RELLENO_ENCABEZADO
    for indice, columna in enumerate(columnas, start=1):
        letra = get_column_letter(indice)
        hoja.column_dimensions[letra].width = _calcular_ancho(hoja[letra])
        formato = _formato_excel(columna)
        if formato:
            for celda in hoja[letra][1:]:
                celda.number_format = formato
    hoja.freeze_panes = "A2"


def _calcular_ancho(celdas):
    """Calcula el ancho de una columna según su texto más largo."""
    largo_maximo = max(
        len(str(celda.value)) for celda in celdas if celda.value is not None
    )
    return min(largo_maximo + 2, ANCHO_MAXIMO_COLUMNA)


def _formato_excel(columna):
    """Devuelve el formato numérico de Excel para una columna, o None."""
    if columna in COLUMNAS_MONEDA:
        return FORMATO_EXCEL_MONEDA
    if columna in COLUMNAS_PRECIO_HORA:
        return FORMATO_EXCEL_PRECIO_HORA
    if columna in COLUMNAS_PORCENTAJE:
        return FORMATO_EXCEL_PORCENTAJE
    if columna in COLUMNAS_FECHA:
        return FORMATO_EXCEL_FECHA
    return None
