# 💳 Bitácora de compras y bloqueos de tarjeta

> **Taller de Programación II · Solemne 3 · Universidad San Sebastián**
> API REST en Python (Flask + SQLite) que ayuda a descubrir por qué se bloquea una tarjeta de crédito.

---

## 🌐 Cómo acceder a la API

| | |
|---|---|
| **URL base** | 👉 **[https://benjaminpedraza2008.pythonanywhere.com/](https://benjaminpedraza2008.pythonanywhere.com/)** |
| **Publicada en** | [PythonAnywhere](https://www.pythonanywhere.com/) (HTTPS, sin contraseña ni inicio de sesión) |
| **Formato** | JSON · se abre desde cualquier navegador (Chrome, Edge, Firefox, Safari) |

**Enlaces listos para pegar en el navegador** (haz clic o copia y pega):

| Qué muestra | URL |
|---|---|
| Presentación de la API y sus rutas | [https://benjaminpedraza2008.pythonanywhere.com/](https://benjaminpedraza2008.pythonanywhere.com/) |
| Listado de compras | [https://benjaminpedraza2008.pythonanywhere.com/compras](https://benjaminpedraza2008.pythonanywhere.com/compras) |
| Un elemento | [https://benjaminpedraza2008.pythonanywhere.com/compras/1](https://benjaminpedraza2008.pythonanywhere.com/compras/1) |
| Un filtro (dermatológicos pagados en una cuota) | [https://benjaminpedraza2008.pythonanywhere.com/compras?categoria=dermatologico&pago_unico=true](https://benjaminpedraza2008.pythonanywhere.com/compras?categoria=dermatologico&pago_unico=true) |
| Resumen de bloqueos (lógica del problema) | [https://benjaminpedraza2008.pythonanywhere.com/resumen](https://benjaminpedraza2008.pythonanywhere.com/resumen) |
| ¿Es riesgoso pagar esto en una cuota? | [https://benjaminpedraza2008.pythonanywhere.com/evaluar?categoria=dermatologico&cuotas=1&monto_clp=25000](https://benjaminpedraza2008.pythonanywhere.com/evaluar?categoria=dermatologico&cuotas=1&monto_clp=25000) |

Los métodos `POST`, `PUT`, `PATCH` y `DELETE` no se pueden probar desde la barra de direcciones: se prueban con los [ejemplos de uso](#-ejemplos-de-uso) más abajo.

---

## 👥 Integrantes

| Nombre completo | Sección (NRC) |
|---|---|
| Benjamin Ignacio Pedraza Oyarce | NRC 27084 |
| Martin Carvacho Aranguiz | NRC 27084 |

**Docente:** Guillermo Servando Fuentes Jaque · **Asignatura:** Taller de Programación II

---

## 🧩 El problema

### 1. ¿Cuál es el problema?
Cuando mi papá paga productos dermatológicos (shampoo y cremas) con su tarjeta **Scotiabank Cencosud** en **un solo pago**, la tarjeta **se bloquea** y no puede seguir comprando hasta que se resuelve. Pasa cada vez que hace ese tipo de compra, y las consecuencias son concretas: queda sin acceso a las ventajas y descuentos que le da la tarjeta (que es justamente la razón por la que la usa) y debe perder tiempo en trámites con el banco para desbloquearla.

Hoy nadie sabe con certeza **qué compras gatillan el bloqueo**: ¿solo los dermatológicos?, ¿solo en una cuota?, ¿depende del monto o del comercio? Sin datos, él solo puede adivinar.

### 2. ¿A quién afecta?
A **mi papá** (un familiar directo de uno de los integrantes).

### 3. ¿Qué datos hay que guardar o consultar?
Por cada compra: **fecha, comercio, categoría del producto, monto, número de cuotas** (1 = un solo pago) y **si la tarjeta se bloqueó** (y por cuántos días). Con ese historial se puede comparar la tasa de bloqueo entre pago único y pago en cuotas, por categoría. Si el patrón es claro, él puede cambiar su forma de pagar, o llevarle al banco evidencia concreta en vez de una impresión.

### 4. ¿Por qué una API?
Porque los datos los registra una persona, pero los pueden usar distintos programas: una **app o página web simple** donde mi papá anote la compra justo después de pagar, una **planilla de Excel / Google Sheets** que lea `/resumen` para ver el patrón, o un **asistente en el celular** que consulte `/evaluar` **antes de pagar** («¿esto es riesgoso en una cuota?»). Una API deja que todos compartan la misma fuente de datos.

> **Privacidad:** los datos incluidos son **ficticios** (marcados como «dato de ejemplo»). La API no admite números de tarjeta (los rechaza) y no contiene nombres, RUT, direcciones ni datos de salud reales.

---

## 📦 Recurso y campos

Recurso: **`/compras`**

| Campo | Tipo | Obligatorio | Reglas de validación |
|---|---|---|---|
| `id` | entero | — (lo asigna el servidor) | Autoincremental. No se puede modificar. |
| `fecha` | texto (fecha) | Sí | Formato `AAAA-MM-DD`, fecha real, entre `2020-01-01` y hoy. |
| `comercio` | texto | Sí | Entre 2 y 60 caracteres, sin caracteres de control. |
| `categoria` | categoría | Sí | Una de: `dermatologico`, `farmacia`, `supermercado`, `hogar`, `ropa`, `otros`. |
| `monto_clp` | entero | Sí | Pesos chilenos, entre 1 y 2.000.000 (sin decimales). |
| `cuotas` | entero | Sí | Entre 1 y 48. `1` = pago en una sola cuota. |
| `tarjeta_bloqueada` | booleano | Sí | `true` o `false` (no se aceptan `"si"`, `1`, etc.). |
| `dias_bloqueada` | entero o `null` | No | Entre 0 y 60. Si `tarjeta_bloqueada` es `false`, debe ser `0` o `null`. |
| `observacion` | texto o `null` | No | Máximo 200 caracteres. Se rechazan secuencias de 13 a 19 dígitos (posible número de tarjeta). |
| `pago_unico` | booleano | — (**calculado**) | `true` cuando `cuotas` es 1. Solo lectura. |

Cualquier campo que no esté en la tabla se rechaza con `400`.

---

## 🛣️ Endpoints

| Método | Ruta | Qué hace | Código esperado |
|---|---|---|---|
| `GET` | `/` | Presenta la API y lista sus rutas | `200` |
| `GET` | `/compras` | Lista compras. Filtros: `categoria`, `cuotas`, `pago_unico`, `bloqueada`, `desde`, `hasta`, `limit` (1–100), `offset` | `200` · `400` si un parámetro es inválido |
| `GET` | `/compras/{id}` | Obtiene una compra | `200` · `404` si no existe · `400` si el id no es un número |
| `POST` | `/compras` | Crea una compra | `201` · `400` datos inválidos · `409` si se llegó al tope de 300 registros |
| `PUT` | `/compras/{id}` | Reemplaza la compra completa | `200` · `400` · `404` |
| `PATCH` | `/compras/{id}` | Modifica solo los campos enviados | `200` · `400` · `404` |
| `DELETE` | `/compras/{id}` | Elimina la compra | `200` · `404` |
| `GET` | `/resumen` | Bloqueos en pago único vs. en cuotas, total y por categoría | `200` |
| `GET` | `/evaluar` | Riesgo de bloqueo de una compra **antes** de pagarla (`categoria` obligatoria; `cuotas` y `monto_clp` opcionales) | `200` · `400` |
| cualquiera | método no soportado en una ruta (ej. `PATCH /compras`) | — | `405` (con cabecera `Allow`) |
| cualquiera | demasiadas peticiones | — | `429` (con cabecera `Retry-After`) |

### 🧠 Lógica propia del problema

* **Campo calculado** `pago_unico` en cada compra.
* **Filtros** por parámetro: `?categoria=dermatologico&pago_unico=true&bloqueada=true`.
* **`GET /resumen`**: cuenta compras y bloqueos en pago único vs. en cuotas, por categoría, y redacta una conclusión (por ejemplo, qué categoría se bloquea más en una cuota).
* **`GET /evaluar`**: antes de pagar, calcula la tasa histórica de bloqueo para esa categoría y modalidad, devuelve un `nivel_riesgo` (`alto` ≥ 50 %, `medio` ≥ 20 %, `bajo`, o `sin_datos` si hay menos de 3 compras comparables) y, si pagar en cuotas ha resultado más seguro, sugiere cuotas con el valor aproximado de cada una.

> ⚠️ Es una **estimación basada en el historial registrado**, no una regla oficial del banco. Para conocer la causa real del bloqueo hay que consultar al banco; la API sirve para llevar evidencia ordenada a esa conversación.

---

## 🧪 Ejemplos de uso

Los ejemplos están en **PowerShell** (Windows 10/11, funciona en PowerShell 5.1 y 7). Primero define la URL base (cámbiala por la real):

```powershell
$base = "https://benjaminpedraza2008.pythonanywhere.com"
```

> Los `id` pueden variar si otras personas han creado o borrado registros; usa el `id` que te devuelva el `POST`. En una base recién creada, el primer registro nuevo recibe el `id` 17, como en estos ejemplos.

### GET — listar y obtener uno

```powershell
Invoke-RestMethod "$base/compras?categoria=dermatologico&pago_unico=true&limit=2" | ConvertTo-Json -Depth 5
Invoke-RestMethod "$base/compras/1" | ConvertTo-Json
```

Respuesta de `GET /compras/1` → **200**:

```json
{
  "id": 1,
  "fecha": "2026-02-10",
  "comercio": "Farmacia Centro",
  "categoria": "dermatologico",
  "monto_clp": 18990,
  "cuotas": 1,
  "pago_unico": true,
  "tarjeta_bloqueada": true,
  "dias_bloqueada": 3,
  "observacion": "Shampoo dermatologico (dato de ejemplo)"
}
```

### POST — crear una compra

```powershell
$compra = @{
  fecha             = "2026-11-20"
  comercio          = "Farmacia Centro"
  categoria         = "dermatologico"
  monto_clp         = 21990
  cuotas            = 1
  tarjeta_bloqueada = $true
  dias_bloqueada    = 2
  observacion       = "Crema hidratante pagada en un solo pago"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "$base/compras" -Body $compra -ContentType "application/json"
```

Respuesta → **201 Created** (cabecera `Location: /compras/17`):

```json
{
  "id": 17,
  "fecha": "2026-11-20",
  "comercio": "Farmacia Centro",
  "categoria": "dermatologico",
  "monto_clp": 21990,
  "cuotas": 1,
  "pago_unico": true,
  "tarjeta_bloqueada": true,
  "dias_bloqueada": 2,
  "observacion": "Crema hidratante pagada en un solo pago"
}
```

### PUT — reemplazar una compra completa

Hay que enviar **todos** los campos obligatorios. Aquí la misma crema, pero pagada en 3 cuotas y sin bloqueo:

```powershell
$reemplazo = @{
  fecha             = "2026-11-20"
  comercio          = "Farmacia Centro"
  categoria         = "dermatologico"
  monto_clp         = 21990
  cuotas            = 3
  tarjeta_bloqueada = $false
  dias_bloqueada    = $null
  observacion       = "Misma crema, ahora en 3 cuotas"
} | ConvertTo-Json

Invoke-RestMethod -Method Put -Uri "$base/compras/17" -Body $reemplazo -ContentType "application/json"
```

Respuesta → **200**:

```json
{
  "id": 17,
  "fecha": "2026-11-20",
  "comercio": "Farmacia Centro",
  "categoria": "dermatologico",
  "monto_clp": 21990,
  "cuotas": 3,
  "pago_unico": false,
  "tarjeta_bloqueada": false,
  "dias_bloqueada": null,
  "observacion": "Misma crema, ahora en 3 cuotas"
}
```

### PATCH — modificar solo algunos campos

```powershell
$cambio = @{ observacion = "Sin bloqueo al pagar en cuotas" } | ConvertTo-Json
Invoke-RestMethod -Method Patch -Uri "$base/compras/17" -Body $cambio -ContentType "application/json"
```

Respuesta → **200** (solo cambió `observacion`; el resto queda igual):

```json
{
  "id": 17,
  "fecha": "2026-11-20",
  "comercio": "Farmacia Centro",
  "categoria": "dermatologico",
  "monto_clp": 21990,
  "cuotas": 3,
  "pago_unico": false,
  "tarjeta_bloqueada": false,
  "dias_bloqueada": null,
  "observacion": "Sin bloqueo al pagar en cuotas"
}
```

### DELETE — eliminar

```powershell
Invoke-RestMethod -Method Delete -Uri "$base/compras/17"
```

Respuesta → **200**:

```json
{
  "mensaje": "Compra 17 eliminada.",
  "id": 17
}
```

Si se vuelve a pedir `GET /compras/17` → **404**:

```json
{
  "error": "No existe una compra con id 17."
}
```

### Error de validación (400)

En PowerShell, los errores HTTP se capturan con `try/catch`:

```powershell
try {
  Invoke-RestMethod -Method Post -Uri "$base/compras" -ContentType "application/json" `
    -Body '{"comercio":"F","categoria":"zapatos"}'
} catch {
  $_.ErrorDetails.Message
}
```

Respuesta → **400**:

```json
{
  "error": "Datos inválidos.",
  "detalles": {
    "fecha": "Campo obligatorio.",
    "monto_clp": "Campo obligatorio.",
    "cuotas": "Campo obligatorio.",
    "tarjeta_bloqueada": "Campo obligatorio.",
    "comercio": "Debe tener entre 2 y 60 caracteres.",
    "categoria": "Debe ser una de: dermatologico, farmacia, supermercado, hogar, ropa, otros."
  }
}
```

### Lógica del problema: ¿es riesgoso pagar esto en una cuota?

```powershell
Invoke-RestMethod "$base/evaluar?categoria=dermatologico&cuotas=1&monto_clp=25000" | ConvertTo-Json -Depth 5
```

Respuesta con los datos de ejemplo → **200**:

```json
{
  "consulta": { "categoria": "dermatologico", "cuotas": 1, "pago_unico": true, "monto_clp": 25000 },
  "historial_categoria": {
    "pago_unico": { "compras": 5, "bloqueos": 4, "tasa_bloqueo_pct": 80.0 },
    "en_cuotas":  { "compras": 3, "bloqueos": 0, "tasa_bloqueo_pct": 0.0 }
  },
  "nivel_riesgo": "alto",
  "recomendacion": "Riesgo alto: 4 de 5 compras similares se bloquearon (80.0%). Pagando en cuotas, solo 0.0% de 3 compras se bloquearon: considera pagar en 2 o 3 cuotas (verifica si tienen interés).",
  "aviso": "Estimación basada en el historial registrado, no en una regla oficial del banco. Para conocer la causa real del bloqueo, consulta directamente al banco.",
  "alternativas_en_cuotas": [
    { "cuotas": 2, "valor_cuota_aprox_clp": 12500 },
    { "cuotas": 3, "valor_cuota_aprox_clp": 8334 }
  ]
}
```

### Ejemplo equivalente con `curl`

```bash
curl -X POST https://benjaminpedraza2008.pythonanywhere.com/compras \
  -H "Content-Type: application/json" \
  -d '{"fecha":"2026-11-20","comercio":"Farmacia Centro","categoria":"dermatologico","monto_clp":21990,"cuotas":1,"tarjeta_bloqueada":true,"dias_bloqueada":2}'
```

---

## 🔒 Seguridad

La API es pública y sin contraseña, así que está diseñada para que nadie pueda abusar de ella:

| Protección | Cómo está implementada | Por qué |
|---|---|---|
| **Límite de peticiones (429)** | 60 peticiones/minuto por visitante en general y 15/minuto para escrituras (`POST/PUT/PATCH/DELETE`). Responde `429` con `Retry-After`. El contador está en SQLite, así que funciona con varios procesos y guarda solo un *hash* de la IP. | Evita que alguien sature el servicio o llene la base con un script. |
| **Topes de datos** | Máximo 300 registros en total (`409` al llegar al tope); cuerpo de la petición ≤ 10 KB (`413`); textos de 2–60 y ≤ 200 caracteres; `monto_clp` ≤ 2.000.000; `cuotas` ≤ 48; `limit` ≤ 100. | Evita llenar el disco o devolver respuestas gigantes. |
| **Validación estricta** | Tipos, rangos, fechas reales y categorías cerradas; rechaza campos desconocidos y `true/false` disfrazados de texto. Los mensajes dicen exactamente qué campo falló. | Datos limpios y mensajes útiles (`400`). |
| **Sin datos sensibles** | Rechaza secuencias de 13–19 dígitos en `observacion` (posible número de tarjeta). Los datos de ejemplo son ficticios. | La API es pública: nadie debería publicar datos bancarios. |
| **Inyección SQL** | Todas las consultas usan parámetros (`?`); los filtros y el orden son listas cerradas, nunca texto del usuario pegado en el SQL. Además la tabla tiene restricciones `CHECK`. | Defensa en profundidad. |
| **Errores sin detalles internos** | Los errores inesperados devuelven un `500` genérico («Error interno del servidor»); el detalle solo queda en el log del servidor. Nunca se muestran rutas, SQL ni *tracebacks*. | No revelar cómo está construido el servidor. |
| **Sin secretos en el código** | No hay contraseñas, tokens ni claves. La configuración opcional (`DB_PATH`, `LIMITE_GENERAL`, etc.) se lee de variables de entorno. El archivo de base de datos (`*.db`) está en `.gitignore`. | Requisito H. |

> Como cualquier API pública sin login, cualquiera puede modificar o borrar registros. Es una decisión de diseño por el requisito de acceso sin contraseña; los topes y el límite de peticiones acotan el daño posible.

---

## ⚙️ Cómo ejecutarla

### Estructura del repositorio

```
api-compras-bloqueo/
├── app.py            # Aplicación Flask: rutas, manejo de errores, cabeceras
├── db.py             # Conexión SQLite, esquema y datos de ejemplo
├── validacion.py     # Reglas de validación de los campos
├── logica.py         # Lógica del problema: /resumen y /evaluar
├── seguridad.py      # Límite de peticiones (429)
├── wsgi.py           # Punto de entrada para PythonAnywhere
├── requirements.txt  # Dependencias (solo Flask)
├── tests/
│   └── test_api.py   # 34 pruebas automáticas
├── .gitignore
└── README.md
```

### Correrla en tu computador

```powershell
git clone https://github.com/benjaminpedraza2025-lab/api-compras-bloqueo.git
cd api-compras-bloqueo
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Abre <http://127.0.0.1:5000/>. La primera vez se crea `datos.db` con los datos de ejemplo. Para volver a empezar, borra `datos.db`.

### Pruebas automáticas

```powershell
python -m unittest discover -s tests -v
```

### Publicarla en PythonAnywhere (gratis, con HTTPS)

1. Crea una cuenta gratuita en [pythonanywhere.com](https://www.pythonanywhere.com/). Tu URL será `https://benjaminpedraza2008.pythonanywhere.com`.
2. Abre una consola **Bash** (pestaña *Consoles*) y ejecuta:
   ```bash
   git clone https://github.com/benjaminpedraza2025-lab/api-compras-bloqueo.git
   cd api-compras-bloqueo
   pip install --user -r requirements.txt
   ```
3. Pestaña **Web** → *Add a new web app* → *Manual configuration* → versión de Python 3.10 o superior.
4. En **Web → Code → Source code**, escribe: `/home/benjaminpedraza2008/api-compras-bloqueo`
5. En **Web → Code → WSGI configuration file**, borra su contenido y pega:
   ```python
   import sys
   ruta = "/home/benjaminpedraza2008/api-compras-bloqueo"
   if ruta not in sys.path:
       sys.path.insert(0, ruta)

   from wsgi import application
   ```
6. Pulsa **Reload** (botón verde). Abre `https://benjaminpedraza2008.pythonanywhere.com/`.
7. Recuerda pulsar **«Run until 3 months from today»** en la pestaña *Web*, para que la API siga publicada hasta recibir la nota.

La base `datos.db` se crea sola en la carpeta del proyecto y **persiste en disco** entre reinicios.

### Variables de entorno opcionales

| Variable | Valor por defecto | Para qué |
|---|---|---|
| `DB_PATH` | `datos.db` junto a `app.py` | Ruta del archivo SQLite |
| `LIMITE_GENERAL` | `60` | Peticiones por minuto por visitante |
| `LIMITE_ESCRITURA` | `15` | Escrituras por minuto por visitante |
| `MAX_REGISTROS` | `300` | Tope de compras guardadas |

---

## 📝 Historial de trabajo

El trabajo se dividió entre ambos integrantes y cada uno realizó commits propios con mensajes descriptivos (ver la pestaña *Commits* del repositorio).

| Integrante | Responsabilidad principal |
|---|---|
| Benjamin Pedraza | Base de datos, rutas CRUD, publicación |
| Martin Carvacho | Validación, lógica del problema, seguridad, pruebas, README |
