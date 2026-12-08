"""Detección de inconsistencias en Savings Plans y reservas ya calculados.

Cada regla de validación es una función que recibe una fila y devuelve
una lista de problemas encontrados, cada uno como una tupla
(nivel, mensaje). Una lista vacía significa que la fila está bien.
"""

import pandas as pd

from savings.calculator import (
    ESTADO_COMPRADO,
    VENCIMIENTO_PROXIMO,
    VENCIMIENTO_VENCIDO,
)
from savings.formatting import formatear_numero

NIVEL_ERROR = "ERROR"
NIVEL_AVISO = "AVISO"

ORIGEN_SAVINGS_PLAN = "Savings Plan"
ORIGEN_RESERVA = "Reserved Instance"

TOLERANCIA_PRECIO = 0.0005

COLUMNAS_OBSERVACION = ["nivel", "origen", "cuenta", "referencia", "mensaje"]


def validar_savings_plans(savings_plans):
    """Revisa los Savings Plans calculados y lista sus inconsistencias.

    Args:
        savings_plans: DataFrame devuelto por
            calculator.calcular_savings_plans.

    Returns:
        DataFrame con una fila por problema encontrado.
    """
    observaciones = []
    for plan in savings_plans.itertuples(index=False):
        problemas = (
            _revisar_costo_on_demand(plan)
            + _revisar_ahorro(plan)
            + _revisar_vencimiento(plan)
        )
        observaciones += _agregar_contexto(
            problemas, ORIGEN_SAVINGS_PLAN, plan.cuenta, plan.tipo_sp
        )
    return pd.DataFrame(observaciones, columns=COLUMNAS_OBSERVACION)


def validar_reservas(reservas):
    """Revisa las reservas calculadas y lista sus inconsistencias.

    Args:
        reservas: DataFrame devuelto por calculator.calcular_reservas,
            con los precios ya completados desde el catálogo.

    Returns:
        DataFrame con una fila por problema encontrado.
    """
    observaciones = []
    for reserva in reservas.itertuples(index=False):
        problemas = (
            _revisar_precios_faltantes(reserva)
            + _revisar_precios_contra_catalogo(reserva)
            + _revisar_fecha_de_compra(reserva)
            + _revisar_ahorro(reserva)
            + _revisar_vencimiento(reserva)
        )
        observaciones += _agregar_contexto(
            problemas, ORIGEN_RESERVA, reserva.cuenta, reserva.nombre_reserva
        )
    return pd.DataFrame(observaciones, columns=COLUMNAS_OBSERVACION)


def _agregar_contexto(problemas, origen, cuenta, referencia):
    """Convierte los problemas de una fila en observaciones completas."""
    return [
        {
            "nivel": nivel,
            "origen": origen,
            "cuenta": cuenta,
            "referencia": referencia,
            "mensaje": mensaje,
        }
        for nivel, mensaje in problemas
    ]


def _revisar_costo_on_demand(plan):
    """Marca como error los Savings Plans sin costo On-Demand."""
    if pd.isna(plan.costo_on_demand_mensual):
        return [(
            NIVEL_ERROR,
            "Sin costo On-Demand: falta en el CSV o en el export de "
            "utilización de la cuenta.",
        )]
    return []


def _revisar_ahorro(fila):
    """Marca como error los planes que no generan ahorro."""
    if pd.isna(fila.ahorro_mensual) or fila.ahorro_mensual > 0:
        return []
    return [(
        NIVEL_ERROR,
        f"No genera ahorro: el costo con plan supera al costo sin plan "
        f"por {formatear_numero(-fila.ahorro_mensual, 2)} USD/mes.",
    )]


def _revisar_vencimiento(fila):
    """Avisa sobre compromisos vencidos o próximos a vencer."""
    fecha_fin = (
        fila.fecha_fin.strftime("%d/%m/%Y")
        if not pd.isna(fila.fecha_fin) else ""
    )
    if fila.vencimiento == VENCIMIENTO_VENCIDO:
        return [(NIVEL_AVISO, f"Vencido el {fecha_fin}.")]
    if fila.vencimiento == VENCIMIENTO_PROXIMO:
        return [(NIVEL_AVISO, f"Vence el {fecha_fin}: evaluar renovación.")]
    return []


def _revisar_precios_faltantes(reserva):
    """Marca como error las reservas sin precio cargado ni en catálogo."""
    if pd.isna(reserva.precio_on_demand_hora) or pd.isna(
        reserva.precio_reservado_hora
    ):
        return [(
            NIVEL_ERROR,
            f"Sin precio para {reserva.tipo_instancia} "
            f"({reserva.motor}, {reserva.multi_az}, {reserva.plazo_anios} "
            f"año/s, {reserva.pago}): cargarlo en el CSV o en el catálogo.",
        )]
    return []


def _revisar_precios_contra_catalogo(reserva):
    """Avisa cuando un precio cargado a mano difiere del catálogo."""
    comparaciones = [
        ("On-Demand", reserva.precio_on_demand_hora,
         reserva.precio_on_demand_hora_catalogo),
        ("reservado", reserva.precio_reservado_hora,
         reserva.precio_reservado_hora_catalogo),
    ]
    problemas = []
    for tipo_precio, cargado, catalogo in comparaciones:
        if _precios_difieren(cargado, catalogo):
            problemas.append((
                NIVEL_AVISO,
                f"Precio {tipo_precio} cargado "
                f"({formatear_numero(cargado, 3)}) distinto al del "
                f"catálogo ({formatear_numero(catalogo, 3)}).",
            ))
    return problemas


def _precios_difieren(cargado, catalogo):
    """Indica si dos precios difieren más allá de la tolerancia."""
    if pd.isna(cargado) or pd.isna(catalogo):
        return False
    return abs(cargado - catalogo) > TOLERANCIA_PRECIO


def _revisar_fecha_de_compra(reserva):
    """Marca como error las reservas compradas sin fecha de inicio."""
    if reserva.estado == ESTADO_COMPRADO and pd.isna(reserva.fecha_inicio):
        return [(NIVEL_ERROR, "Figura como COMPRADO pero no tiene fecha.")]
    return []
