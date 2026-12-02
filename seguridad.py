"""Protección contra abuso (Requisito F): límite de peticiones por IP -> 429.

El contador vive en SQLite (no en memoria) para que funcione aunque el servicio
use varios procesos y para que sobreviva a reinicios. Se guarda un hash de la IP,
nunca la IP en claro.
"""
import hashlib
import os
import time

from flask import current_app, g, jsonify, request

import db

METODOS_ESCRITURA = ("POST", "PUT", "PATCH", "DELETE")
VENTANA_SEGUNDOS = 60


def _ip_cliente():
    """IP del visitante. Detrás de un proxy se usa la última IP de X-Forwarded-For,
    que es la que agregó el proxy del hosting (las anteriores las puede falsear el cliente)."""
    reenviada = request.headers.get("X-Forwarded-For", "")
    if reenviada:
        return reenviada.split(",")[-1].strip()[:64]
    real = request.headers.get("X-Real-IP", "")  # lo agrega el proxy de PythonAnywhere
    if real:
        return real.strip()[:64]
    return request.remote_addr or "desconocida"


def _hash_ip(ip):
    sal = os.environ.get("SAL_LIMITE", "api-compras")  # opcional: configurable como variable de entorno
    return hashlib.sha256((sal + ip).encode("utf-8")).hexdigest()[:24]


def aplicar_limite():
    """Se ejecuta antes de cada petición. Devuelve una respuesta 429 si se excedió el límite."""
    ahora = int(time.time())
    ventana = ahora // VENTANA_SEGUNDOS
    segundos_restantes = VENTANA_SEGUNDOS - (ahora % VENTANA_SEGUNDOS)
    huella = _hash_ip(_ip_cliente())

    cubos = [("general", current_app.config["LIMITE_GENERAL"])]
    if request.method in METODOS_ESCRITURA:
        cubos.append(("escritura", current_app.config["LIMITE_ESCRITURA"]))

    conexion = db.get_db()
    excedido = None
    for nombre, limite in cubos:
        clave = "%s:%s" % (nombre, huella)
        conexion.execute(
            "INSERT INTO limite_peticiones (clave, ventana, cuenta) VALUES (?, ?, 1) "
            "ON CONFLICT (clave, ventana) DO UPDATE SET cuenta = cuenta + 1",
            (clave, ventana),
        )
        cuenta = conexion.execute(
            "SELECT cuenta FROM limite_peticiones WHERE clave = ? AND ventana = ?", (clave, ventana)
        ).fetchone()[0]
        if nombre == "general":
            g.limite_restante = max(0, limite - cuenta)
            g.limite_total = limite
        if cuenta > limite and excedido is None:
            excedido = (nombre, limite)
        if cuenta == 1:  # ventana nueva: limpiar contadores viejos
            conexion.execute("DELETE FROM limite_peticiones WHERE ventana < ?", (ventana - 5,))
    conexion.commit()

    if excedido:
        nombre, limite = excedido
        detalle = ("Demasiadas peticiones de escritura (máximo %d por minuto)." % limite
                   if nombre == "escritura"
                   else "Demasiadas peticiones (máximo %d por minuto)." % limite)
        respuesta = jsonify({"error": detalle, "reintentar_en_segundos": segundos_restantes})
        respuesta.status_code = 429
        respuesta.headers["Retry-After"] = str(segundos_restantes)
        return respuesta
    return None
