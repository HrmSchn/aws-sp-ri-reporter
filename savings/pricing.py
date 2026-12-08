"""Búsqueda de precios por hora de las reservas en el catálogo de AWS.

Un precio se identifica por la combinación de servicio, tipo de
instancia, motor, Multi-AZ, plazo y forma de pago. Los precios cargados
a mano en el CSV de reservas tienen prioridad sobre los del catálogo.
"""

CLAVES_PRECIO = [
    "servicio",
    "tipo_instancia",
    "motor",
    "multi_az",
    "plazo_anios",
    "pago",
]

COLUMNAS_PRECIO = ["precio_on_demand_hora", "precio_reservado_hora"]
SUFIJO_CATALOGO = "_catalogo"


def completar_precios(reservas, catalogo):
    """Completa los precios vacíos de las reservas con los del catálogo.

    Además de completar los precios, agrega columnas con el sufijo
    "_catalogo" que guardan el precio de referencia, para poder detectar
    luego los precios cargados a mano que no coinciden con el catálogo.
    Si una reserva no tiene precio en el catálogo, sus precios quedan
    vacíos (NaN).

    Args:
        reservas: DataFrame devuelto por loader.cargar_reservas.
        catalogo: DataFrame devuelto por loader.cargar_catalogo_precios.

    Returns:
        Nuevo DataFrame con los precios completados.
    """
    precios_catalogo = catalogo[CLAVES_PRECIO + COLUMNAS_PRECIO]
    resultado = reservas.merge(
        precios_catalogo,
        on=CLAVES_PRECIO,
        how="left",
        suffixes=("", SUFIJO_CATALOGO),
    )
    for columna in COLUMNAS_PRECIO:
        resultado[columna] = resultado[columna].fillna(
            resultado[columna + SUFIJO_CATALOGO]
        )
    return resultado
