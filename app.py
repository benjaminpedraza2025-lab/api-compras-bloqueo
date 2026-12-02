"""API REST: Bitácora de compras y bloqueos de tarjeta.

Problema real: cuando mi papá paga productos dermatológicos (shampoo, cremas) en un
solo pago con su tarjeta Scotiabank Cencosud, la tarjeta se bloquea. Esta API registra
cada compra y si hubo bloqueo, y calcula qué modalidad de pago es más riesgosa.
"""
import logging
import os
import re

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

import db
import logica
import seguridad
import validacion as val

RUTA_BASE = os.path.dirname(os.path.abspath(__file__))
_RE_ID = re.compile(r"^\d{1,9}$")

MENSAJES_HTTP = {
    400: "Petición inválida.",
    404: "Ruta o recurso no encontrado.",
    405: "Método no permitido para esta ruta.",
    413: "El cuerpo de la petición es demasiado grande (máximo 10 KB).",
    415: "Tipo de contenido no soportado.",
}


class ErrorApi(Exception):
    """Error controlado que se convierte en una respuesta JSON clara."""

    def __init__(self, codigo, mensaje, detalles=None):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles


def fila_a_dict(fila):
    return {
        "id": fila["id"],
        "fecha": fila["fecha"],
        "comercio": fila["comercio"],
        "categoria": fila["categoria"],
        "monto_clp": fila["monto_clp"],
        "cuotas": fila["cuotas"],
        "pago_unico": fila["cuotas"] == 1,          # campo calculado
        "tarjeta_bloqueada": bool(fila["tarjeta_bloqueada"]),
        "dias_bloqueada": fila["dias_bloqueada"],
        "observacion": fila["observacion"],
    }


def leer_json():
    datos = request.get_json(force=True, silent=True)
    if not isinstance(datos, dict):
        raise ErrorApi(400, "El cuerpo de la petición debe ser un objeto JSON válido.")
    return datos


def parsear_id(texto):
    if not _RE_ID.match(texto):
        raise ErrorApi(400, "El id debe ser un número entero positivo.")
    return int(texto)


def obtener_compra(id_compra):
    fila = db.get_db().execute("SELECT * FROM compras WHERE id = ?", (id_compra,)).fetchone()
    if fila is None:
        raise ErrorApi(404, "No existe una compra con id %d." % id_compra)
    return fila


def entero_param(nombre, defecto, minimo, maximo):
    crudo = request.args.get(nombre)
    if crudo is None:
        return defecto
    if not re.match(r"^-?\d{1,9}$", crudo) or not (minimo <= int(crudo) <= maximo):
        raise ErrorApi(400, "El parámetro '%s' debe ser un entero entre %d y %d." % (nombre, minimo, maximo))
    return int(crudo)


def todas_las_compras():
    filas = db.get_db().execute("SELECT categoria, cuotas, tarjeta_bloqueada FROM compras").fetchall()
    return [dict(f) for f in filas]


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        DB_PATH=os.environ.get("DB_PATH", os.path.join(RUTA_BASE, "datos.db")),
        LIMITE_GENERAL=int(os.environ.get("LIMITE_GENERAL", 60)),       # peticiones/min por IP
        LIMITE_ESCRITURA=int(os.environ.get("LIMITE_ESCRITURA", 15)),   # POST/PUT/PATCH/DELETE por min por IP
        MAX_REGISTROS=int(os.environ.get("MAX_REGISTROS", 300)),        # tope de compras en la base
        MAX_CONTENT_LENGTH=10 * 1024,                                   # 10 KB por petición
    )
    if config:
        app.config.update(config)

    # JSON legible en el navegador y con tildes
    try:
        app.json.ensure_ascii = False
        app.json.sort_keys = False
        app.json.compact = False
    except AttributeError:  # Flask < 2.2
        app.config["JSON_AS_ASCII"] = False
        app.config["JSON_SORT_KEYS"] = False

    logging.basicConfig(level=logging.INFO)
    db.init_app(app)

    # ------------------------------------------------------------------ hooks
    @app.before_request
    def limitar_peticiones():
        return seguridad.aplicar_limite()

    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers["Access-Control-Allow-Origin"] = "*"
        respuesta.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        respuesta.headers["Access-Control-Allow-Headers"] = "Content-Type"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["Cache-Control"] = "no-store"
        if "limite_total" in g:
            respuesta.headers["X-RateLimit-Limit"] = str(g.limite_total)
            respuesta.headers["X-RateLimit-Remaining"] = str(g.limite_restante)
        return respuesta

    # ---------------------------------------------------------------- errores
    @app.errorhandler(ErrorApi)
    def manejar_error_api(error):
        cuerpo = {"error": error.mensaje}
        if error.detalles:
            cuerpo["detalles"] = error.detalles
        respuesta = jsonify(cuerpo)
        respuesta.status_code = error.codigo
        return respuesta

    @app.errorhandler(HTTPException)
    def manejar_http(error):
        respuesta = jsonify({"error": MENSAJES_HTTP.get(error.code, "Error en la petición.")})
        respuesta.status_code = error.code or 500
        if error.code == 405 and getattr(error, "valid_methods", None):
            respuesta.headers["Allow"] = ", ".join(error.valid_methods)
        return respuesta

    @app.errorhandler(Exception)
    def manejar_inesperado(error):
        app.logger.exception("Error inesperado")  # el detalle queda solo en el log del servidor
        respuesta = jsonify({"error": "Error interno del servidor."})
        respuesta.status_code = 500
        return respuesta

    # ----------------------------------------------------------------- rutas
    @app.route("/", methods=["GET"])
    def inicio():
        base = request.host_url.rstrip("/")
        return jsonify({
            "nombre": "Bitácora de compras y bloqueos de tarjeta",
            "version": "1.0",
            "descripcion": ("Registra compras y si la tarjeta se bloqueó, y calcula qué modalidad de pago "
                            "(una sola cuota o en cuotas) tiene más riesgo de bloqueo en cada categoría."),
            "rutas": [
                {"metodo": "GET", "ruta": "/", "descripcion": "Presentación de la API (esta respuesta)"},
                {"metodo": "GET", "ruta": "/compras", "descripcion": "Listar compras (filtros: categoria, cuotas, pago_unico, bloqueada, desde, hasta, limit, offset)"},
                {"metodo": "GET", "ruta": "/compras/{id}", "descripcion": "Obtener una compra"},
                {"metodo": "POST", "ruta": "/compras", "descripcion": "Crear una compra"},
                {"metodo": "PUT", "ruta": "/compras/{id}", "descripcion": "Reemplazar una compra completa"},
                {"metodo": "PATCH", "ruta": "/compras/{id}", "descripcion": "Modificar campos de una compra"},
                {"metodo": "DELETE", "ruta": "/compras/{id}", "descripcion": "Eliminar una compra"},
                {"metodo": "GET", "ruta": "/resumen", "descripcion": "Bloqueos en pago único vs. en cuotas, por categoría"},
                {"metodo": "GET", "ruta": "/evaluar?categoria=...&cuotas=...&monto_clp=...", "descripcion": "Riesgo de bloqueo de una compra antes de pagarla"},
            ],
            "ejemplos": [
                base + "/compras",
                base + "/compras/1",
                base + "/compras?categoria=dermatologico&pago_unico=true",
                base + "/resumen",
                base + "/evaluar?categoria=dermatologico&cuotas=1&monto_clp=25000",
            ],
            "categorias_validas": list(val.CATEGORIAS),
        })

    @app.route("/compras", methods=["GET"])
    def listar_compras():
        condiciones, parametros = [], []

        categoria = request.args.get("categoria")
        if categoria is not None:
            if categoria not in val.CATEGORIAS:
                raise ErrorApi(400, "El parámetro 'categoria' debe ser uno de: %s." % ", ".join(val.CATEGORIAS))
            condiciones.append("categoria = ?")
            parametros.append(categoria)

        if request.args.get("cuotas") is not None:
            condiciones.append("cuotas = ?")
            parametros.append(entero_param("cuotas", None, val.CUOTAS_MIN, val.CUOTAS_MAX))

        for nombre, condicion in (("pago_unico", "cuotas = 1"), ("bloqueada", "tarjeta_bloqueada = 1")):
            crudo = request.args.get(nombre)
            if crudo is not None:
                valor = val.parsear_bool_texto(crudo)
                if valor is None:
                    raise ErrorApi(400, "El parámetro '%s' debe ser true o false." % nombre)
                condiciones.append(condicion if valor else "NOT (%s)" % condicion)

        for nombre, operador in (("desde", ">="), ("hasta", "<=")):
            crudo = request.args.get(nombre)
            if crudo is not None:
                fecha = val.parsear_fecha(crudo)
                if fecha is None:
                    raise ErrorApi(400, "El parámetro '%s' debe ser una fecha AAAA-MM-DD." % nombre)
                condiciones.append("fecha %s ?" % operador)
                parametros.append(fecha.isoformat())

        limite = entero_param("limit", 20, 1, 100)
        desplazamiento = entero_param("offset", 0, 0, 1_000_000)

        donde = (" WHERE " + " AND ".join(condiciones)) if condiciones else ""
        conexion = db.get_db()
        total = conexion.execute("SELECT COUNT(*) FROM compras" + donde, parametros).fetchone()[0]
        filas = conexion.execute(
            "SELECT * FROM compras" + donde + " ORDER BY fecha DESC, id DESC LIMIT ? OFFSET ?",
            parametros + [limite, desplazamiento],
        ).fetchall()
        return jsonify({"total": total, "limit": limite, "offset": desplazamiento,
                        "resultados": [fila_a_dict(f) for f in filas]})

    @app.route("/compras/<id_texto>", methods=["GET"])
    def obtener_una(id_texto):
        return jsonify(fila_a_dict(obtener_compra(parsear_id(id_texto))))

    @app.route("/compras", methods=["POST"])
    def crear_compra():
        datos = leer_json()
        compra, errores = val.validar_compra(datos)
        if errores:
            raise ErrorApi(400, "Datos inválidos.", errores)

        conexion = db.get_db()
        if conexion.execute("SELECT COUNT(*) FROM compras").fetchone()[0] >= app.config["MAX_REGISTROS"]:
            raise ErrorApi(409, "Se alcanzó el máximo de %d registros. Elimina alguno para agregar más."
                           % app.config["MAX_REGISTROS"])

        cursor = conexion.execute(
            "INSERT INTO compras (fecha, comercio, categoria, monto_clp, cuotas, tarjeta_bloqueada, "
            "dias_bloqueada, observacion) VALUES (?,?,?,?,?,?,?,?)",
            (compra["fecha"], compra["comercio"], compra["categoria"], compra["monto_clp"], compra["cuotas"],
             int(compra["tarjeta_bloqueada"]), compra["dias_bloqueada"], compra["observacion"]),
        )
        conexion.commit()
        respuesta = jsonify(fila_a_dict(obtener_compra(cursor.lastrowid)))
        respuesta.status_code = 201
        respuesta.headers["Location"] = "/compras/%d" % cursor.lastrowid
        return respuesta

    def guardar(id_compra, compra):
        conexion = db.get_db()
        conexion.execute(
            "UPDATE compras SET fecha=?, comercio=?, categoria=?, monto_clp=?, cuotas=?, "
            "tarjeta_bloqueada=?, dias_bloqueada=?, observacion=? WHERE id=?",
            (compra["fecha"], compra["comercio"], compra["categoria"], compra["monto_clp"], compra["cuotas"],
             int(compra["tarjeta_bloqueada"]), compra["dias_bloqueada"], compra["observacion"], id_compra),
        )
        conexion.commit()
        return jsonify(fila_a_dict(obtener_compra(id_compra)))

    @app.route("/compras/<id_texto>", methods=["PUT"])
    def reemplazar_compra(id_texto):
        id_compra = parsear_id(id_texto)
        obtener_compra(id_compra)  # 404 si no existe
        compra, errores = val.validar_compra(leer_json())
        if errores:
            raise ErrorApi(400, "Datos inválidos.", errores)
        return guardar(id_compra, compra)

    @app.route("/compras/<id_texto>", methods=["PATCH"])
    def modificar_compra(id_texto):
        id_compra = parsear_id(id_texto)
        actual = fila_a_dict(obtener_compra(id_compra))
        cambios = leer_json()
        if not cambios:
            raise ErrorApi(400, "Envía al menos un campo para modificar.")
        if "id" in cambios or "pago_unico" in cambios:
            raise ErrorApi(400, "Los campos 'id' y 'pago_unico' no se pueden modificar.")

        combinado = {campo: actual[campo] for campo in val.CAMPOS_PERMITIDOS}
        combinado.update(cambios)
        # Si se desbloquea la tarjeta y no se indica dias_bloqueada, se limpia ese campo.
        if cambios.get("tarjeta_bloqueada") is False and "dias_bloqueada" not in cambios:
            combinado["dias_bloqueada"] = None

        compra, errores = val.validar_compra(combinado)
        if errores:
            raise ErrorApi(400, "Datos inválidos.", errores)
        return guardar(id_compra, compra)

    @app.route("/compras/<id_texto>", methods=["DELETE"])
    def eliminar_compra(id_texto):
        id_compra = parsear_id(id_texto)
        obtener_compra(id_compra)
        conexion = db.get_db()
        conexion.execute("DELETE FROM compras WHERE id = ?", (id_compra,))
        conexion.commit()
        return jsonify({"mensaje": "Compra %d eliminada." % id_compra, "id": id_compra})

    @app.route("/resumen", methods=["GET"])
    def resumen():
        return jsonify(logica.resumen(todas_las_compras()))

    @app.route("/evaluar", methods=["GET"])
    def evaluar():
        categoria = request.args.get("categoria")
        if categoria is None:
            raise ErrorApi(400, "Falta el parámetro obligatorio 'categoria'.")
        if categoria not in val.CATEGORIAS:
            raise ErrorApi(400, "El parámetro 'categoria' debe ser uno de: %s." % ", ".join(val.CATEGORIAS))
        cuotas = entero_param("cuotas", 1, val.CUOTAS_MIN, val.CUOTAS_MAX)
        monto = None
        if request.args.get("monto_clp") is not None:
            monto = entero_param("monto_clp", None, val.MONTO_MIN, val.MONTO_MAX)
        return jsonify(logica.evaluar(todas_las_compras(), categoria, cuotas, monto))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
