"""Carga y validación de formato de los archivos de entrada en CSV.

Este módulo solo se ocupa de leer los archivos y verificar que tengan
las columnas y los tipos de datos esperados. Los cálculos de costos y
ahorros se hacen en otros módulos del paquete.
"""

from pathlib import Path

import pandas as pd

COLUMNAS_SAVINGS_PLANS = [
    "cuenta",
    "empresa",
    "fecha_inicio",
    "plazo_anios",
    "tipo_sp",
    "pago",
    "upfront",
    "commit_hora",
    "costo_on_demand_mensual",
    "owner",
    "comprador",
]

COLUMNAS_NUMERICAS_SAVINGS_PLANS = [
    "plazo_anios",
    "upfront",
    "commit_hora",
    "costo_on_demand_mensual",
]

COLUMNAS_RESERVAS = [
    "cuenta",
    "empresa",
    "ambiente",
    "nombre_reserva",
    "nombre_instancia",
    "fecha_inicio",
    "plazo_anios",
    "estado",
    "servicio",
    "tipo_instancia",
    "motor",
    "edicion",
    "licencia",
    "multi_az",
    "cantidad",
    "pago",
    "upfront",
    "precio_on_demand_hora",
    "precio_reservado_hora",
    "owner",
]

COLUMNAS_NUMERICAS_RESERVAS = [
    "plazo_anios",
    "cantidad",
    "upfront",
    "precio_on_demand_hora",
    "precio_reservado_hora",
]

COLUMNAS_CATALOGO_PRECIOS = [
    "servicio",
    "tipo_instancia",
    "motor",
    "multi_az",
    "plazo_anios",
    "pago",
    "precio_on_demand_hora",
    "precio_reservado_hora",
]

COLUMNAS_NUMERICAS_CATALOGO_PRECIOS = [
    "plazo_anios",
    "precio_on_demand_hora",
    "precio_reservado_hora",
]

COLUMNAS_CUENTAS = [
    "id_cuenta",
    "cuenta",
    "empresa",
    "ambiente",
    "owner",
    "comprador",
]

COLUMNAS_FECHA = ["fecha_inicio"]
FORMATO_FECHA = "%Y-%m-%d"


class ErrorDeDatos(Exception):
    """Error de formato o de contenido en un archivo de entrada."""


def cargar_savings_plans(ruta):
    """Carga el archivo CSV de Savings Plans.

    Args:
        ruta: Ruta al archivo CSV.

    Returns:
        DataFrame con los Savings Plans, con fechas y números convertidos.

    Raises:
        ErrorDeDatos: Si el archivo no existe, está vacío o tiene un
            formato inválido.
    """
    return _cargar_csv(
        ruta,
        COLUMNAS_SAVINGS_PLANS,
        COLUMNAS_NUMERICAS_SAVINGS_PLANS,
        COLUMNAS_FECHA,
    )


def cargar_reservas(ruta):
    """Carga el archivo CSV de Reserved Instances.

    Las reservas en estado NO COMPRADO pueden no tener fecha de inicio;
    en ese caso la fecha queda vacía (NaT). Los precios por hora también
    pueden quedar vacíos para completarlos luego desde el catálogo.

    Args:
        ruta: Ruta al archivo CSV.

    Returns:
        DataFrame con las reservas, con fechas y números convertidos.

    Raises:
        ErrorDeDatos: Si el archivo no existe, está vacío o tiene un
            formato inválido.
    """
    return _cargar_csv(
        ruta, COLUMNAS_RESERVAS, COLUMNAS_NUMERICAS_RESERVAS, COLUMNAS_FECHA
    )


def cargar_catalogo_precios(ruta):
    """Carga el catálogo de precios por hora de AWS.

    Args:
        ruta: Ruta al archivo CSV del catálogo.

    Returns:
        DataFrame con un precio On-Demand y uno reservado por combinación
        de servicio, tipo de instancia, motor, Multi-AZ, plazo y pago.

    Raises:
        ErrorDeDatos: Si el archivo no existe, está vacío o tiene un
            formato inválido.
    """
    return _cargar_csv(
        ruta,
        COLUMNAS_CATALOGO_PRECIOS,
        COLUMNAS_NUMERICAS_CATALOGO_PRECIOS,
    )


def cargar_cuentas(ruta):
    """Carga el CSV que relaciona cada ID de cuenta de AWS con sus datos.

    Todas las columnas se leen como texto para no perder los ceros a la
    izquierda de los IDs de cuenta (por ejemplo, 012345678901).

    Args:
        ruta: Ruta al archivo CSV de cuentas.

    Returns:
        Diccionario {id_cuenta: {"cuenta": ..., "empresa": ..., ...}}.

    Raises:
        ErrorDeDatos: Si el archivo no existe, está vacío o le faltan
            columnas.
    """
    ruta = Path(ruta)
    cuentas = _leer_archivo(ruta, tipos=str)
    _validar_columnas(cuentas, COLUMNAS_CUENTAS, ruta)
    return cuentas.set_index("id_cuenta").to_dict("index")


def _cargar_csv(ruta, columnas_requeridas, columnas_numericas,
                columnas_fecha=()):
    """Lee un CSV y valida sus columnas, fechas y valores numéricos."""
    ruta = Path(ruta)
    datos = _leer_archivo(ruta)
    _validar_columnas(datos, columnas_requeridas, ruta)
    for columna in columnas_fecha:
        datos[columna] = _convertir_fechas(datos[columna], ruta)
    for columna in columnas_numericas:
        datos[columna] = _convertir_numeros(datos[columna], columna, ruta)
    return datos


def _leer_archivo(ruta, tipos=None):
    """Lee el CSV y traduce los errores de lectura a ErrorDeDatos."""
    try:
        return pd.read_csv(ruta, dtype=tipos)
    except FileNotFoundError:
        raise ErrorDeDatos(f"No se encontró el archivo: {ruta}") from None
    except pd.errors.EmptyDataError:
        raise ErrorDeDatos(f"El archivo está vacío: {ruta}") from None


def _validar_columnas(datos, columnas_requeridas, ruta):
    """Verifica que el CSV tenga todas las columnas requeridas."""
    faltantes = [
        columna for columna in columnas_requeridas
        if columna not in datos.columns
    ]
    if faltantes:
        raise ErrorDeDatos(
            f"Faltan columnas en {ruta.name}: {', '.join(faltantes)}"
        )


def _convertir_fechas(columna, ruta):
    """Convierte una columna de texto a fechas con formato AAAA-MM-DD."""
    try:
        return pd.to_datetime(columna, format=FORMATO_FECHA)
    except ValueError as error:
        raise ErrorDeDatos(f"Fecha inválida en {ruta.name}: {error}") from None


def _convertir_numeros(columna, nombre_columna, ruta):
    """Convierte una columna a valores numéricos."""
    try:
        return pd.to_numeric(columna)
    except ValueError as error:
        raise ErrorDeDatos(
            f"Valor no numérico en la columna '{nombre_columna}' "
            f"de {ruta.name}: {error}"
        ) from None
