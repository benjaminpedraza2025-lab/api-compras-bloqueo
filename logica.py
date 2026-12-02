"""Lógica propia del problema (Requisito D).

Idea: el padre registra cada compra y si la tarjeta se bloqueó. Con ese historial
la API calcula qué modalidad (pago único o en cuotas) se ha bloqueado más en cada
categoría y avisa ANTES de pagar si la compra que va a hacer es riesgosa.

Importante: es una estimación basada en SU historial, no una regla oficial del banco.
"""
import math

MIN_MUESTRA = 3          # compras mínimas para considerar confiable una tasa
UMBRAL_ALTO = 50.0       # % de bloqueos desde el cual el riesgo es "alto"
UMBRAL_MEDIO = 20.0      # % de bloqueos desde el cual el riesgo es "medio"

AVISO = ("Estimación basada en el historial registrado, no en una regla oficial del banco. "
         "Para conocer la causa real del bloqueo, consulta directamente al banco.")


def _tasa(bloqueos, compras):
    return round(100.0 * bloqueos / compras, 1) if compras else None


def _contar(filas):
    compras = len(filas)
    bloqueos = sum(1 for f in filas if f["tarjeta_bloqueada"])
    return {"compras": compras, "bloqueos": bloqueos, "tasa_bloqueo_pct": _tasa(bloqueos, compras)}


def _nivel(conteo):
    if conteo["compras"] < MIN_MUESTRA:
        return "sin_datos"
    tasa = conteo["tasa_bloqueo_pct"]
    if tasa >= UMBRAL_ALTO:
        return "alto"
    if tasa >= UMBRAL_MEDIO:
        return "medio"
    return "bajo"


def resumen(filas):
    """Estadísticas de bloqueos: pago único vs. en cuotas, en total y por categoría."""
    unico = [f for f in filas if f["cuotas"] == 1]
    cuotas = [f for f in filas if f["cuotas"] > 1]

    categorias = []
    for nombre in sorted({f["categoria"] for f in filas}):
        de_categoria = [f for f in filas if f["categoria"] == nombre]
        categorias.append({
            "categoria": nombre,
            "pago_unico": _contar([f for f in de_categoria if f["cuotas"] == 1]),
            "en_cuotas": _contar([f for f in de_categoria if f["cuotas"] > 1]),
        })

    # Categoría con mayor tasa de bloqueo en pago único (con muestra suficiente)
    candidatas = [c for c in categorias if c["pago_unico"]["compras"] >= MIN_MUESTRA]
    peor = max(candidatas, key=lambda c: c["pago_unico"]["tasa_bloqueo_pct"], default=None)

    if not filas:
        conclusion = "Aún no hay compras registradas."
    elif peor and peor["pago_unico"]["tasa_bloqueo_pct"] >= UMBRAL_MEDIO:
        conclusion = ("La categoría con más bloqueos en pago único es '%s' (%s%% de %d compras)."
                      % (peor["categoria"], peor["pago_unico"]["tasa_bloqueo_pct"],
                         peor["pago_unico"]["compras"]))
        if peor["en_cuotas"]["compras"] >= MIN_MUESTRA:
            conclusion += " En cuotas, esa categoría tiene %s%% de bloqueos." % peor["en_cuotas"]["tasa_bloqueo_pct"]
    else:
        conclusion = "No se observa ninguna categoría con una tasa de bloqueo alta en pago único."

    return {
        "total_compras": len(filas),
        "total_bloqueos": sum(1 for f in filas if f["tarjeta_bloqueada"]),
        "por_modalidad": {"pago_unico": _contar(unico), "en_cuotas": _contar(cuotas)},
        "por_categoria": categorias,
        "conclusion": conclusion,
        "aviso": AVISO,
    }


def evaluar(filas, categoria, cuotas, monto=None):
    """Evalúa el riesgo de bloqueo de una compra que aún NO se ha hecho."""
    de_categoria = [f for f in filas if f["categoria"] == categoria]
    unico = _contar([f for f in de_categoria if f["cuotas"] == 1])
    en_cuotas = _contar([f for f in de_categoria if f["cuotas"] > 1])

    propia = unico if cuotas == 1 else en_cuotas
    modalidad = "pago_unico" if cuotas == 1 else "en_cuotas"
    nivel = _nivel(propia)
    sugerencias = []

    if nivel == "sin_datos":
        recomendacion = ("Hay pocos registros (%d) de '%s' en %s para estimar el riesgo. "
                         "Registra más compras para obtener una evaluación."
                         % (propia["compras"], categoria, modalidad.replace("_", " ")))
    elif nivel == "bajo":
        recomendacion = ("Riesgo bajo: %d de %d compras similares se bloquearon (%s%%)."
                         % (propia["bloqueos"], propia["compras"], propia["tasa_bloqueo_pct"]))
    else:
        recomendacion = ("Riesgo %s: %d de %d compras similares se bloquearon (%s%%)."
                         % (nivel, propia["bloqueos"], propia["compras"], propia["tasa_bloqueo_pct"]))
        if cuotas == 1:
            if en_cuotas["compras"] >= MIN_MUESTRA and en_cuotas["tasa_bloqueo_pct"] < propia["tasa_bloqueo_pct"]:
                recomendacion += (" Pagando en cuotas, solo %s%% de %d compras se bloquearon: "
                                  "considera pagar en 2 o 3 cuotas (verifica si tienen interés)."
                                  % (en_cuotas["tasa_bloqueo_pct"], en_cuotas["compras"]))
                if monto:
                    sugerencias = [{"cuotas": n, "valor_cuota_aprox_clp": math.ceil(monto / n)} for n in (2, 3)]
            else:
                recomendacion += (" Aún hay pocos registros en cuotas para comparar: "
                                  "prueba con cuotas y regístralo.")

    resultado = {
        "consulta": {"categoria": categoria, "cuotas": cuotas, "pago_unico": cuotas == 1, "monto_clp": monto},
        "historial_categoria": {"pago_unico": unico, "en_cuotas": en_cuotas},
        "nivel_riesgo": nivel,
        "recomendacion": recomendacion,
        "aviso": AVISO,
    }
    if sugerencias:
        resultado["alternativas_en_cuotas"] = sugerencias
    return resultado
