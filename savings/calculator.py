"""Cálculo de costos, ahorros y vencimientos de Savings Plans y reservas.

Todos los montos son estimaciones mensuales en dólares, calculadas con
el estándar de facturación de AWS de 730 horas por mes. Los resultados
de Savings Plans y de reservas comparten los mismos nombres de columna
para poder resumirlos juntos.
"""

import pandas as pd

HORAS_POR_MES = 730
MESES_POR_ANIO = 12
DIAS_AVISO_VENCIMIENTO = 30

VENCIMIENTO_OK = "OK"
VENCIMIENTO_PROXIMO = "POR VENCER"
VENCIMIENTO_VENCIDO = "VENCIDO"
VENCIMIENTO_SIN_FECHA = "SIN FECHA"


def calcular_savings_plans(savings_plans, fecha_referencia):
    """Calcula costos, ahorros y vencimientos de cada Savings Plan.

    El costo con plan es el commitment por hora durante un mes, más la
    parte proporcional del pago upfront si lo hubiera.

    Args:
        savings_plans: DataFrame devuelto por loader.cargar_savings_plans.
        fecha_referencia: Fecha contra la que se evalúan los vencimientos.

    Returns:
        Copia del DataFrame con las columnas calculadas agregadas.
    """
    resultado = savings_plans.copy()
    resultado["costo_sin_plan_mensual"] = resultado["costo_on_demand_mensual"]
    resultado["costo_con_plan_mensual"] = (
        resultado["commit_hora"] * HORAS_POR_MES
        + calcular_upfront_mensual(
            resultado["upfront"], resultado["plazo_anios"]
        )
    )
    return _agregar_ahorros_y_vencimientos(resultado, fecha_referencia)


def calcular_reservas(reservas, fecha_referencia):
    """Calcula costos, ahorros y vencimientos de cada Reserved Instance.

    Args:
        reservas: DataFrame devuelto por loader.cargar_reservas.
        fecha_referencia: Fecha contra la que se evalúan los vencimientos.

    Returns:
        Copia del DataFrame con las columnas calculadas agregadas.
    """
    resultado = reservas.copy()
    horas_mensuales = resultado["cantidad"] * HORAS_POR_MES
    resultado["costo_sin_plan_mensual"] = (
        resultado["precio_on_demand_hora"] * horas_mensuales
    )
    resultado["costo_con_plan_mensual"] = (
        resultado["precio_reservado_hora"] * horas_mensuales
        + calcular_upfront_mensual(
            resultado["upfront"], resultado["plazo_anios"]
        )
    )
    return _agregar_ahorros_y_vencimientos(resultado, fecha_referencia)


def calcular_upfront_mensual(upfront, plazo_anios):
    """Reparte el pago upfront en partes iguales a lo largo del plazo.

    Args:
        upfront: Monto pagado por adelantado.
        plazo_anios: Duración del compromiso en años.

    Returns:
        Monto del upfront que corresponde a cada mes.
    """
    return upfront / (plazo_anios * MESES_POR_ANIO)


def calcular_porcentaje_ahorro(ahorro, costo_sin_plan):
    """Calcula el porcentaje de ahorro sobre el costo sin plan.

    Si el costo sin plan es cero, el porcentaje es cero para evitar
    una división por cero.

    Args:
        ahorro: Ahorro mensual.
        costo_sin_plan: Costo mensual sin Savings Plan ni reserva.

    Returns:
        Porcentaje de ahorro, entre 0 y 100 cuando el plan conviene.
    """
    costo_valido = costo_sin_plan.where(costo_sin_plan != 0)
    return (ahorro / costo_valido * 100).fillna(0)


def calcular_fecha_fin(fecha_inicio, plazo_anios):
    """Calcula la fecha de fin de un compromiso.

    Args:
        fecha_inicio: Fecha de compra, o NaT si todavía no se compró.
        plazo_anios: Duración del compromiso en años.

    Returns:
        Fecha de fin, o NaT si no hay fecha de inicio.
    """
    if pd.isna(fecha_inicio):
        return pd.NaT
    return fecha_inicio + pd.DateOffset(years=int(plazo_anios))


def clasificar_vencimiento(fecha_fin, fecha_referencia):
    """Indica si un compromiso está vigente, por vencer o vencido.

    Args:
        fecha_fin: Fecha de fin del compromiso, o NaT.
        fecha_referencia: Fecha contra la que se compara.

    Returns:
        Uno de los estados VENCIMIENTO_* definidos en este módulo.
    """
    if pd.isna(fecha_fin):
        return VENCIMIENTO_SIN_FECHA
    if fecha_fin < fecha_referencia:
        return VENCIMIENTO_VENCIDO
    limite_aviso = fecha_referencia + pd.Timedelta(days=DIAS_AVISO_VENCIMIENTO)
    if fecha_fin <= limite_aviso:
        return VENCIMIENTO_PROXIMO
    return VENCIMIENTO_OK


def _agregar_ahorros_y_vencimientos(resultado, fecha_referencia):
    """Agrega las columnas de ahorro y vencimiento comunes a SP y RI."""
    resultado["ahorro_mensual"] = (
        resultado["costo_sin_plan_mensual"]
        - resultado["costo_con_plan_mensual"]
    )
    resultado["ahorro_anual"] = resultado["ahorro_mensual"] * MESES_POR_ANIO
    resultado["porcentaje_ahorro"] = calcular_porcentaje_ahorro(
        resultado["ahorro_mensual"], resultado["costo_sin_plan_mensual"]
    )
    resultado["fecha_fin"] = [
        calcular_fecha_fin(fecha, plazo)
        for fecha, plazo in zip(
            resultado["fecha_inicio"], resultado["plazo_anios"]
        )
    ]
    resultado["vencimiento"] = [
        clasificar_vencimiento(fecha_fin, fecha_referencia)
        for fecha_fin in resultado["fecha_fin"]
    ]
    return resultado
