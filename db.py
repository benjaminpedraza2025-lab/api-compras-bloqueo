"""Acceso a la base de datos SQLite (persistencia en disco)."""
import sqlite3

from flask import current_app, g

ESQUEMA = """
CREATE TABLE IF NOT EXISTS compras (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha             TEXT    NOT NULL,
    comercio          TEXT    NOT NULL CHECK (length(comercio) BETWEEN 2 AND 60),
    categoria         TEXT    NOT NULL,
    monto_clp         INTEGER NOT NULL CHECK (monto_clp BETWEEN 1 AND 2000000),
    cuotas            INTEGER NOT NULL CHECK (cuotas BETWEEN 1 AND 48),
    tarjeta_bloqueada INTEGER NOT NULL CHECK (tarjeta_bloqueada IN (0, 1)),
    dias_bloqueada    INTEGER CHECK (dias_bloqueada IS NULL OR dias_bloqueada BETWEEN 0 AND 60),
    observacion       TEXT    CHECK (observacion IS NULL OR length(observacion) <= 200)
);

CREATE TABLE IF NOT EXISTS limite_peticiones (
    clave   TEXT    NOT NULL,
    ventana INTEGER NOT NULL,
    cuenta  INTEGER NOT NULL,
    PRIMARY KEY (clave, ventana)
);

CREATE TABLE IF NOT EXISTS meta (
    clave TEXT PRIMARY KEY,
    valor TEXT
);
"""

# Datos FICTICIOS que representan la situación (no son compras reales).
# (fecha, comercio, categoria, monto_clp, cuotas, bloqueada, dias, observacion)
DATOS_EJEMPLO = [
    ("2026-02-10", "Farmacia Centro", "dermatologico", 18990, 1, 1, 3, "Shampoo dermatologico (dato de ejemplo)"),
    ("2026-02-14", "Supermercado Local", "supermercado", 45600, 1, 0, None, "Dato de ejemplo"),
    ("2026-03-05", "Farmacia Barrio", "dermatologico", 24500, 1, 1, 2, "Crema hidratante (dato de ejemplo)"),
    ("2026-03-12", "Supermercado Local", "supermercado", 38200, 1, 0, None, "Dato de ejemplo"),
    ("2026-03-28", "Farmacia Centro", "dermatologico", 15990, 1, 1, 1, "Shampoo antihongos (dato de ejemplo)"),
    ("2026-04-02", "Supermercado Local", "supermercado", 52100, 1, 0, None, "Dato de ejemplo"),
    ("2026-04-15", "Farmacia Mall", "dermatologico", 32900, 1, 0, None, "Crema, sin bloqueo (dato de ejemplo)"),
    ("2026-04-22", "Tienda Hogar", "hogar", 89990, 1, 0, None, "Dato de ejemplo"),
    ("2026-05-02", "Farmacia Centro", "dermatologico", 27900, 3, 0, None, "Pagado en 3 cuotas (dato de ejemplo)"),
    ("2026-05-14", "Farmacia Centro", "farmacia", 12990, 1, 0, None, "Medicamento comun (dato de ejemplo)"),
    ("2026-05-20", "Farmacia Barrio", "dermatologico", 21900, 2, 0, None, "Pagado en 2 cuotas (dato de ejemplo)"),
    ("2026-06-03", "Farmacia Barrio", "farmacia", 8990, 1, 0, None, "Dato de ejemplo"),
    ("2026-06-11", "Farmacia Mall", "dermatologico", 29900, 3, 0, None, "Pagado en 3 cuotas (dato de ejemplo)"),
    ("2026-06-30", "Farmacia Centro", "dermatologico", 19900, 1, 1, 2, "Crema para dermatitis (dato de ejemplo)"),
    ("2026-07-08", "Tienda Ropa", "ropa", 35990, 1, 0, None, "Dato de ejemplo"),
    ("2026-08-01", "Farmacia Mall", "farmacia", 15990, 1, 0, None, "Dato de ejemplo"),
]


def get_db():
    """Una conexión por petición, reutilizada dentro de esa petición."""
    if "db" not in g:
        conexion = sqlite3.connect(current_app.config["DB_PATH"], timeout=10)
        conexion.row_factory = sqlite3.Row
        g.db = conexion
    return g.db


def cerrar_db(_error=None):
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def iniciar_db():
    """Crea las tablas y, solo la primera vez, carga los datos de ejemplo."""
    conexion = get_db()
    conexion.executescript(ESQUEMA)
    ya_cargado = conexion.execute("SELECT valor FROM meta WHERE clave = 'datos_ejemplo'").fetchone()
    if not ya_cargado:
        conexion.executemany(
            "INSERT INTO compras (fecha, comercio, categoria, monto_clp, cuotas, "
            "tarjeta_bloqueada, dias_bloqueada, observacion) VALUES (?,?,?,?,?,?,?,?)",
            DATOS_EJEMPLO,
        )
        conexion.execute("INSERT INTO meta (clave, valor) VALUES ('datos_ejemplo', 'cargados')")
        conexion.commit()


def init_app(app):
    app.teardown_appcontext(cerrar_db)
    with app.app_context():
        iniciar_db()
