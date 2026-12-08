"""Importación de exports de AWS al formato de entrada del programa.

Lee los archivos JSON que genera AWS CLI para cada cuenta y los
convierte en las mismas tablas que devuelve loader.py. De esta forma el
resto del programa funciona igual, vengan los datos de un CSV cargado a
mano o de un export de AWS.

Estructura esperada: una subcarpeta por ID de cuenta, con estos
archivos (todos opcionales) y el comando de AWS CLI que genera cada uno:

    savings_plans.json
        aws savingsplans describe-savings-plans
    sp_utilizacion.json
        aws ce get-savings-plans-utilization-details
    rds_reservas.json
        aws rds describe-reserved-db-instances
    opensearch_reservas.json
        aws opensearch describe-reserved-instances
    elasticache_reservas.json
        aws elasticache describe-reserved-cache-nodes
"""

import json
from pathlib import Path

import pandas as pd

from savings.calculator import ESTADO_COMPRADO
from savings.loader import (
    COLUMNAS_NUMERICAS_RESERVAS,
    COLUMNAS_NUMERICAS_SAVINGS_PLANS,
    COLUMNAS_RESERVAS,
    COLUMNAS_SAVINGS_PLANS,
    ErrorDeDatos,
)

ARCHIVO_SAVINGS_PLANS = "savings_plans.json"
ARCHIVO_UTILIZACION_SP = "sp_utilizacion.json"
ARCHIVO_RESERVAS_RDS = "rds_reservas.json"
ARCHIVO_RESERVAS_OPENSEARCH = "opensearch_reservas.json"
ARCHIVO_RESERVAS_ELASTICACHE = "elasticache_reservas.json"

ESTADO_ACTIVO_AWS = "active"
SEGUNDOS_POR_ANIO = 365 * 24 * 60 * 60
FRECUENCIA_POR_HORA = "Hourly"

# ElastiCache y OpenSearch no tienen Multi-AZ en sus reservas: se usa
# Single-AZ, igual que en las planillas de reportes.
MULTI_AZ_NO_APLICA = "Single-AZ"

TIPOS_SAVINGS_PLAN = {
    "Compute": "Compute",
    "EC2Instance": "EC2 Instance",
    "SageMaker": "SageMaker",
}

FORMAS_DE_PAGO_OPENSEARCH = {
    "NO_UPFRONT": "No Upfront",
    "PARTIAL_UPFRONT": "Partial Upfront",
    "ALL_UPFRONT": "All Upfront",
}

# ProductDescription de RDS -> (motor, edición, licencia)
MOTORES_RDS = {
    "postgresql": ("PostgreSQL", None, None),
    "mysql": ("MySQL", None, None),
    "mariadb": ("MariaDB", None, None),
    "oracle-se2(li)": ("Oracle", "Standard Edition 2", "License Included"),
    "oracle-se2(byol)": ("Oracle", "Standard Edition 2",
                         "Bring Your Own License"),
    "oracle-ee(byol)": ("Oracle", "Enterprise Edition",
                        "Bring Your Own License"),
}


def importar_exports(carpeta, cuentas):
    """Convierte los exports de todas las cuentas en tablas de SP y RI.

    Solo se importan los compromisos en estado activo. Los precios
    On-Demand de las reservas quedan vacíos para completarlos luego
    desde el catálogo de precios.

    Args:
        carpeta: Carpeta con una subcarpeta por ID de cuenta.
        cuentas: Diccionario devuelto por loader.cargar_cuentas.

    Returns:
        Tupla (savings_plans, reservas) con las mismas columnas que
        devuelven loader.cargar_savings_plans y loader.cargar_reservas.

    Raises:
        ErrorDeDatos: Si la carpeta no existe, una cuenta no figura en
            el archivo de cuentas o un JSON es inválido.
    """
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        raise ErrorDeDatos(f"No se encontró la carpeta de exports: {carpeta}")

    savings_plans = []
    reservas = []
    for carpeta_cuenta in sorted(carpeta.iterdir()):
        if not carpeta_cuenta.is_dir():
            continue
        cuenta = _buscar_cuenta(carpeta_cuenta.name, cuentas)
        savings_plans += _importar_savings_plans(carpeta_cuenta, cuenta)
        reservas += _importar_reservas(carpeta_cuenta, cuenta)

    return (
        _armar_tabla(savings_plans, COLUMNAS_SAVINGS_PLANS,
                     COLUMNAS_NUMERICAS_SAVINGS_PLANS),
        _armar_tabla(reservas, COLUMNAS_RESERVAS,
                     COLUMNAS_NUMERICAS_RESERVAS),
    )


def _buscar_cuenta(id_cuenta, cuentas):
    """Devuelve los datos de una cuenta o avisa si no está registrada."""
    if id_cuenta not in cuentas:
        raise ErrorDeDatos(
            f"La cuenta {id_cuenta} tiene exports pero no figura en el "
            f"archivo de cuentas."
        )
    return cuentas[id_cuenta]


def _leer_json(ruta, clave):
    """Lee un export JSON y devuelve la lista guardada en `clave`.

    Si el archivo no existe devuelve una lista vacía, porque no todas
    las cuentas usan todos los servicios.
    """
    if not ruta.exists():
        return []
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ErrorDeDatos(f"JSON inválido en {ruta}: {error}") from None
    return contenido.get(clave, [])


def _esta_activo(estado):
    """Indica si un compromiso de AWS está activo."""
    return str(estado).lower() == ESTADO_ACTIVO_AWS


def _convertir_a_anios(segundos):
    """Convierte la duración de AWS, en segundos, a años enteros."""
    return round(segundos / SEGUNDOS_POR_ANIO)


def _importar_savings_plans(carpeta_cuenta, cuenta):
    """Convierte los Savings Plans activos de una cuenta en filas."""
    planes = _leer_json(carpeta_cuenta / ARCHIVO_SAVINGS_PLANS, "savingsPlans")
    costos = _leer_costos_on_demand(carpeta_cuenta)
    return [
        _crear_fila_savings_plan(plan, cuenta, costos)
        for plan in planes
        if _esta_activo(plan["state"])
    ]


def _leer_costos_on_demand(carpeta_cuenta):
    """Devuelve el costo On-Demand equivalente de cada Savings Plan.

    Returns:
        Diccionario {ARN del Savings Plan: costo On-Demand del período}.
    """
    detalles = _leer_json(
        carpeta_cuenta / ARCHIVO_UTILIZACION_SP,
        "SavingsPlansUtilizationDetails",
    )
    return {
        detalle["SavingsPlanArn"]:
            float(detalle["Savings"]["OnDemandCostEquivalent"])
        for detalle in detalles
    }


def _crear_fila_savings_plan(plan, cuenta, costos):
    """Arma una fila de Savings Plan a partir del export de AWS.

    Como commit por hora se usa el pago recurrente: el upfront se suma
    aparte, prorrateado, en calculator.calcular_savings_plans.
    """
    return {
        "cuenta": cuenta["cuenta"],
        "empresa": cuenta["empresa"],
        "fecha_inicio": plan["start"],
        "plazo_anios": _convertir_a_anios(plan["termDurationInSeconds"]),
        "tipo_sp": TIPOS_SAVINGS_PLAN.get(
            plan["savingsPlanType"], plan["savingsPlanType"]
        ),
        "pago": plan["paymentOption"],
        "upfront": float(plan["upfrontPaymentAmount"]),
        "commit_hora": float(plan["recurringPaymentAmount"]),
        "costo_on_demand_mensual": costos.get(plan["savingsPlanArn"]),
        "owner": cuenta["owner"],
        "comprador": cuenta["comprador"],
    }


def _importar_reservas(carpeta_cuenta, cuenta):
    """Convierte las reservas activas de una cuenta en filas."""
    fuentes = [
        (ARCHIVO_RESERVAS_RDS, "ReservedDBInstances", _crear_fila_rds),
        (ARCHIVO_RESERVAS_OPENSEARCH, "ReservedInstances",
         _crear_fila_opensearch),
        (ARCHIVO_RESERVAS_ELASTICACHE, "ReservedCacheNodes",
         _crear_fila_elasticache),
    ]
    filas = []
    for archivo, clave, crear_fila in fuentes:
        for reserva in _leer_json(carpeta_cuenta / archivo, clave):
            if _esta_activo(reserva["State"]):
                filas.append(crear_fila(reserva, cuenta))
    return filas


def _crear_fila_rds(reserva, cuenta):
    """Arma una fila a partir de una reserva de RDS."""
    descripcion = reserva["ProductDescription"]
    motor, edicion, licencia = MOTORES_RDS.get(
        descripcion, (descripcion, None, None)
    )
    return _crear_fila_reserva(
        reserva,
        cuenta,
        servicio="RDS",
        nombre_reserva=reserva["ReservedDBInstanceId"],
        tipo_instancia=reserva["DBInstanceClass"],
        motor=motor,
        edicion=edicion,
        licencia=licencia,
        multi_az="Multi-AZ" if reserva["MultiAZ"] else "Single-AZ",
        cantidad=reserva["DBInstanceCount"],
        pago=reserva["OfferingType"],
    )


def _crear_fila_opensearch(reserva, cuenta):
    """Arma una fila a partir de una reserva de OpenSearch."""
    return _crear_fila_reserva(
        reserva,
        cuenta,
        servicio="OpenSearch",
        nombre_reserva=reserva["ReservationName"],
        tipo_instancia=reserva["InstanceType"],
        motor="OpenSearch",
        edicion=None,
        licencia=None,
        multi_az=MULTI_AZ_NO_APLICA,
        cantidad=reserva["InstanceCount"],
        pago=FORMAS_DE_PAGO_OPENSEARCH.get(
            reserva["PaymentOption"], reserva["PaymentOption"]
        ),
    )


def _crear_fila_elasticache(reserva, cuenta):
    """Arma una fila a partir de una reserva de ElastiCache."""
    return _crear_fila_reserva(
        reserva,
        cuenta,
        servicio="ElastiCache",
        nombre_reserva=reserva["ReservedCacheNodeId"],
        tipo_instancia=reserva["CacheNodeType"],
        motor=reserva["ProductDescription"].capitalize(),
        edicion=None,
        licencia=None,
        multi_az=MULTI_AZ_NO_APLICA,
        cantidad=reserva["CacheNodeCount"],
        pago=reserva["OfferingType"],
    )


def _crear_fila_reserva(reserva, cuenta, **datos_del_servicio):
    """Completa los campos comunes a las reservas de todos los servicios.

    Una reserva no está atada a una instancia en particular, por eso el
    nombre de instancia queda vacío.
    """
    return {
        "cuenta": cuenta["cuenta"],
        "empresa": cuenta["empresa"],
        "ambiente": cuenta["ambiente"],
        "nombre_instancia": None,
        "fecha_inicio": reserva["StartTime"],
        "plazo_anios": _convertir_a_anios(reserva["Duration"]),
        "estado": ESTADO_COMPRADO,
        "upfront": float(reserva["FixedPrice"]),
        "precio_on_demand_hora": None,
        "precio_reservado_hora": _calcular_precio_por_hora(reserva),
        "owner": cuenta["owner"],
        **datos_del_servicio,
    }


def _calcular_precio_por_hora(reserva):
    """Suma el precio de uso y los cargos recurrentes por hora."""
    cargos_por_hora = sum(
        cargo["RecurringChargeAmount"]
        for cargo in reserva.get("RecurringCharges", [])
        if cargo["RecurringChargeFrequency"] == FRECUENCIA_POR_HORA
    )
    return reserva["UsagePrice"] + cargos_por_hora


def _armar_tabla(filas, columnas, columnas_numericas):
    """Convierte las filas en un DataFrame con fechas y números.

    Cada servicio de AWS escribe las fechas con un formato ISO 8601
    levemente distinto (con o sin milisegundos), por eso se aceptan
    todas las variantes. Las fechas se pasan a UTC y se les quita la
    hora, para compararlas con la fecha de referencia del reporte.
    """
    tabla = pd.DataFrame(filas, columns=columnas)
    try:
        fechas = pd.to_datetime(
            tabla["fecha_inicio"], utc=True, format="ISO8601"
        )
    except ValueError as error:
        raise ErrorDeDatos(f"Fecha inválida en los exports: {error}") from None
    tabla["fecha_inicio"] = fechas.dt.tz_localize(None).dt.normalize()
    for columna in columnas_numericas:
        tabla[columna] = pd.to_numeric(tabla[columna])
    return tabla
