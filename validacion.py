"""Validación de los datos que llegan a la API (Requisito E)."""
import re
from datetime import date, timedelta

CATEGORIAS = ("dermatologico", "farmacia", "supermercado", "hogar", "ropa", "otros")

CAMPOS_REQUERIDOS = ("fecha", "comercio", "categoria", "monto_clp", "cuotas", "tarjeta_bloqueada")
CAMPOS_OPCIONALES = ("dias_bloqueada", "observacion")
CAMPOS_PERMITIDOS = CAMPOS_REQUERIDOS + CAMPOS_OPCIONALES

MONTO_MIN, MONTO_MAX = 1, 2_000_000
CUOTAS_MIN, CUOTAS_MAX = 1, 48
DIAS_MIN, DIAS_MAX = 0, 60
COMERCIO_MIN, COMERCIO_MAX = 2, 60
OBSERVACION_MAX = 200
FECHA_MINIMA = date(2020, 1, 1)

_RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RE_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
# Evita que alguien escriba por error un número de tarjeta (13 a 19 dígitos).
_RE_POSIBLE_TARJETA = re.compile(r"(?:\d[ -]?){13,19}")


def es_entero(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def parsear_fecha(texto):
    """Devuelve un date o None si el texto no es una fecha AAAA-MM-DD real."""
    if not isinstance(texto, str) or not _RE_FECHA.match(texto):
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def parsear_bool_texto(texto):
    """Para parámetros de la URL: true/false/1/0/si/no. Devuelve None si no se entiende."""
    valor = str(texto).strip().lower()
    if valor in ("true", "1", "si", "sí"):
        return True
    if valor in ("false", "0", "no"):
        return False
    return None


def validar_compra(datos):
    """Valida una compra completa. Devuelve (compra_limpia, errores).

    `errores` es un diccionario {campo: mensaje}; si está vacío, los datos son válidos.
    """
    errores = {}

    desconocidos = sorted(set(datos) - set(CAMPOS_PERMITIDOS))
    for campo in desconocidos:
        errores[str(campo)[:40]] = "Campo no permitido."

    for campo in CAMPOS_REQUERIDOS:
        if campo not in datos or datos[campo] is None:
            errores[campo] = "Campo obligatorio."

    limpio = {}

    # fecha
    if "fecha" not in errores and "fecha" in datos:
        fecha = parsear_fecha(datos["fecha"])
        if fecha is None:
            errores["fecha"] = "Debe ser una fecha real con formato AAAA-MM-DD (ej: 2026-11-20)."
        elif fecha < FECHA_MINIMA:
            errores["fecha"] = "La fecha no puede ser anterior a 2020-01-01."
        elif fecha > date.today() + timedelta(days=1):
            errores["fecha"] = "La fecha no puede estar en el futuro."
        else:
            limpio["fecha"] = fecha.isoformat()

    # comercio
    if "comercio" not in errores and "comercio" in datos:
        comercio = datos["comercio"]
        if not isinstance(comercio, str):
            errores["comercio"] = "Debe ser texto."
        else:
            comercio = comercio.strip()
            if not (COMERCIO_MIN <= len(comercio) <= COMERCIO_MAX):
                errores["comercio"] = "Debe tener entre %d y %d caracteres." % (COMERCIO_MIN, COMERCIO_MAX)
            elif _RE_CONTROL.search(comercio):
                errores["comercio"] = "No puede contener caracteres de control."
            else:
                limpio["comercio"] = comercio

    # categoria
    if "categoria" not in errores and "categoria" in datos:
        if datos["categoria"] not in CATEGORIAS:
            errores["categoria"] = "Debe ser una de: %s." % ", ".join(CATEGORIAS)
        else:
            limpio["categoria"] = datos["categoria"]

    # monto_clp
    if "monto_clp" not in errores and "monto_clp" in datos:
        monto = datos["monto_clp"]
        if not es_entero(monto):
            errores["monto_clp"] = "Debe ser un número entero (pesos chilenos, sin decimales)."
        elif not (MONTO_MIN <= monto <= MONTO_MAX):
            errores["monto_clp"] = "Debe estar entre %d y %d." % (MONTO_MIN, MONTO_MAX)
        else:
            limpio["monto_clp"] = monto

    # cuotas
    if "cuotas" not in errores and "cuotas" in datos:
        cuotas = datos["cuotas"]
        if not es_entero(cuotas):
            errores["cuotas"] = "Debe ser un número entero (1 = pago en una sola cuota)."
        elif not (CUOTAS_MIN <= cuotas <= CUOTAS_MAX):
            errores["cuotas"] = "Debe estar entre %d y %d." % (CUOTAS_MIN, CUOTAS_MAX)
        else:
            limpio["cuotas"] = cuotas

    # tarjeta_bloqueada
    if "tarjeta_bloqueada" not in errores and "tarjeta_bloqueada" in datos:
        if not isinstance(datos["tarjeta_bloqueada"], bool):
            errores["tarjeta_bloqueada"] = "Debe ser true o false."
        else:
            limpio["tarjeta_bloqueada"] = datos["tarjeta_bloqueada"]

    # dias_bloqueada (opcional)
    dias = datos.get("dias_bloqueada")
    if dias is not None:
        if not es_entero(dias):
            errores["dias_bloqueada"] = "Debe ser un número entero de días."
        elif not (DIAS_MIN <= dias <= DIAS_MAX):
            errores["dias_bloqueada"] = "Debe estar entre %d y %d." % (DIAS_MIN, DIAS_MAX)
        elif limpio.get("tarjeta_bloqueada") is False and dias > 0:
            errores["dias_bloqueada"] = "Si la tarjeta no se bloqueó, dias_bloqueada debe ser 0 o null."
        else:
            limpio["dias_bloqueada"] = dias
    else:
        limpio["dias_bloqueada"] = None

    # observacion (opcional)
    observacion = datos.get("observacion")
    if observacion is not None:
        if not isinstance(observacion, str):
            errores["observacion"] = "Debe ser texto."
        else:
            observacion = observacion.strip()
            if len(observacion) > OBSERVACION_MAX:
                errores["observacion"] = "Máximo %d caracteres." % OBSERVACION_MAX
            elif _RE_CONTROL.search(observacion):
                errores["observacion"] = "No puede contener caracteres de control."
            elif _RE_POSIBLE_TARJETA.search(observacion):
                errores["observacion"] = "No escribas números de tarjeta ni datos bancarios."
            else:
                limpio["observacion"] = observacion or None
    else:
        limpio["observacion"] = None

    return limpio, errores
