"""Formato de números para mostrar montos y precios al usuario."""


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
