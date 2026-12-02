"""Pruebas automáticas. Ejecutar con:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402

VALIDA = {
    "fecha": "2026-11-20",
    "comercio": "Farmacia Centro",
    "categoria": "dermatologico",
    "monto_clp": 21990,
    "cuotas": 1,
    "tarjeta_bloqueada": True,
    "dias_bloqueada": 2,
    "observacion": "Crema hidratante pagada en un solo pago",
}


class BaseTest(unittest.TestCase):
    config_extra = {}

    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        config = {"DB_PATH": os.path.join(self.carpeta.name, "test.db"),
                  "LIMITE_GENERAL": 100000, "LIMITE_ESCRITURA": 100000}
        config.update(self.config_extra)
        self.app = create_app(config)
        self.cliente = self.app.test_client()

    def tearDown(self):
        self.carpeta.cleanup()


class TestRutasYMetodos(BaseTest):
    def test_inicio_presenta_la_api(self):
        r = self.cliente.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("rutas", r.get_json())

    def test_listar_y_obtener(self):
        r = self.cliente.get("/compras")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["total"], 16)
        self.assertEqual(self.cliente.get("/compras/1").status_code, 200)

    def test_get_inexistente_404(self):
        r = self.cliente.get("/compras/9999")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.get_json())

    def test_id_invalido_400(self):
        self.assertEqual(self.cliente.get("/compras/abc").status_code, 400)

    def test_post_201_y_persiste(self):
        r = self.cliente.post("/compras", json=VALIDA)
        self.assertEqual(r.status_code, 201)
        nuevo = r.get_json()
        self.assertTrue(nuevo["pago_unico"])
        self.assertTrue(r.headers["Location"].endswith("/compras/%d" % nuevo["id"]))
        # Persistencia real: una app nueva sobre el mismo archivo ve el registro.
        otra = create_app({"DB_PATH": self.app.config["DB_PATH"], "LIMITE_GENERAL": 100000})
        self.assertEqual(otra.test_client().get("/compras/%d" % nuevo["id"]).status_code, 200)

    def test_put_reemplaza(self):
        cambio = dict(VALIDA, comercio="Farmacia Barrio", cuotas=3, tarjeta_bloqueada=False, dias_bloqueada=None)
        r = self.cliente.put("/compras/1", json=cambio)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["comercio"], "Farmacia Barrio")
        self.assertFalse(r.get_json()["pago_unico"])

    def test_put_incompleto_400(self):
        r = self.cliente.put("/compras/1", json={"comercio": "Solo esto"})
        self.assertEqual(r.status_code, 400)

    def test_put_y_patch_y_delete_inexistente_404(self):
        self.assertEqual(self.cliente.put("/compras/9999", json=VALIDA).status_code, 404)
        self.assertEqual(self.cliente.patch("/compras/9999", json={"cuotas": 2}).status_code, 404)
        self.assertEqual(self.cliente.delete("/compras/9999").status_code, 404)

    def test_patch_parcial(self):
        r = self.cliente.patch("/compras/1", json={"cuotas": 3, "tarjeta_bloqueada": False})
        self.assertEqual(r.status_code, 200)
        datos = r.get_json()
        self.assertEqual(datos["cuotas"], 3)
        self.assertFalse(datos["tarjeta_bloqueada"])
        self.assertIsNone(datos["dias_bloqueada"])
        self.assertEqual(datos["comercio"], "Farmacia Centro")  # lo no enviado no cambia

    def test_patch_vacio_o_con_id_400(self):
        self.assertEqual(self.cliente.patch("/compras/1", json={}).status_code, 400)
        self.assertEqual(self.cliente.patch("/compras/1", json={"id": 5}).status_code, 400)

    def test_delete_200_y_luego_404(self):
        self.assertEqual(self.cliente.delete("/compras/1").status_code, 200)
        self.assertEqual(self.cliente.get("/compras/1").status_code, 404)

    def test_metodo_no_permitido_405(self):
        for metodo in ("patch", "put", "delete"):
            r = getattr(self.cliente, metodo)("/compras", json={})
            self.assertEqual(r.status_code, 405, metodo)
            self.assertIn("error", r.get_json())
        self.assertEqual(self.cliente.post("/compras/1", json=VALIDA).status_code, 405)
        self.assertEqual(self.cliente.post("/resumen", json={}).status_code, 405)

    def test_ruta_inexistente_404_json(self):
        r = self.cliente.get("/no-existe")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.get_json())


class TestFiltros(BaseTest):
    def test_filtro_categoria_y_pago_unico(self):
        r = self.cliente.get("/compras?categoria=dermatologico&pago_unico=true")
        datos = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(datos["total"], 5)
        self.assertTrue(all(c["categoria"] == "dermatologico" and c["pago_unico"] for c in datos["resultados"]))

    def test_filtro_bloqueada_y_cuotas(self):
        self.assertEqual(self.cliente.get("/compras?bloqueada=true").get_json()["total"], 4)
        self.assertEqual(self.cliente.get("/compras?cuotas=3").get_json()["total"], 2)

    def test_filtro_fechas_y_paginacion(self):
        r = self.cliente.get("/compras?desde=2026-06-01&hasta=2026-06-30&limit=1")
        datos = r.get_json()
        self.assertEqual(datos["total"], 3)
        self.assertEqual(len(datos["resultados"]), 1)

    def test_parametros_invalidos_400(self):
        for url in ("/compras?categoria=zapatos", "/compras?cuotas=abc", "/compras?pago_unico=quizas",
                    "/compras?desde=2026-13-45", "/compras?limit=100000", "/compras?offset=-1",
                    "/compras?limit=1;DROP TABLE compras"):
            self.assertEqual(self.cliente.get(url).status_code, 400, url)

    def test_inyeccion_sql_no_rompe(self):
        r = self.cliente.get("/compras?categoria=' OR '1'='1")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.cliente.get("/compras").get_json()["total"], 16)


class TestValidacion(BaseTest):
    def post(self, **cambios):
        cuerpo = dict(VALIDA)
        cuerpo.update(cambios)
        return self.cliente.post("/compras", json=cuerpo)

    def test_campos_faltantes(self):
        r = self.cliente.post("/compras", json={})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(len(r.get_json()["detalles"]), 6)

    def test_tipos_y_rangos(self):
        casos = [
            {"fecha": "20-11-2026"}, {"fecha": "2026-02-30"}, {"fecha": "2999-01-01"}, {"fecha": "2019-12-31"},
            {"comercio": "A"}, {"comercio": "x" * 61}, {"comercio": 123},
            {"categoria": "zapatos"},
            {"monto_clp": 0}, {"monto_clp": 2000001}, {"monto_clp": "mucho"}, {"monto_clp": 100.5}, {"monto_clp": True},
            {"cuotas": 0}, {"cuotas": 49}, {"cuotas": "1"},
            {"tarjeta_bloqueada": "si"}, {"tarjeta_bloqueada": 1},
            {"dias_bloqueada": 61}, {"dias_bloqueada": -1}, {"dias_bloqueada": "dos"},
            {"observacion": "x" * 201}, {"observacion": 5},
        ]
        for caso in casos:
            self.assertEqual(self.post(**caso).status_code, 400, caso)

    def test_campo_desconocido_y_dias_sin_bloqueo(self):
        self.assertEqual(self.post(admin=True).status_code, 400)
        self.assertEqual(self.post(tarjeta_bloqueada=False, dias_bloqueada=3).status_code, 400)

    def test_rechaza_numero_de_tarjeta(self):
        self.assertEqual(self.post(observacion="mi tarjeta 4111 1111 1111 1111").status_code, 400)

    def test_json_malformado_400(self):
        r = self.cliente.post("/compras", data="{no es json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.cliente.post("/compras", data="[1,2,3]", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_cuerpo_demasiado_grande_413(self):
        r = self.cliente.post("/compras", data="x" * 20000, content_type="application/json")
        self.assertEqual(r.status_code, 413)

    def test_errores_sin_detalles_internos(self):
        r = self.cliente.post("/compras", json={"comercio": "x" * 61})
        texto = r.get_data(as_text=True).lower()
        for prohibido in ("traceback", "sqlite", "file ", ".py"):
            self.assertNotIn(prohibido, texto)

    def test_tope_de_registros_409(self):
        app = create_app({"DB_PATH": os.path.join(self.carpeta.name, "tope.db"), "MAX_REGISTROS": 17,
                          "LIMITE_GENERAL": 1000, "LIMITE_ESCRITURA": 1000})
        c = app.test_client()
        self.assertEqual(c.post("/compras", json=VALIDA).status_code, 201)
        self.assertEqual(c.post("/compras", json=VALIDA).status_code, 409)


class TestLogica(BaseTest):
    def test_resumen(self):
        datos = self.cliente.get("/resumen").get_json()
        self.assertEqual(datos["total_compras"], 16)
        self.assertEqual(datos["por_modalidad"]["pago_unico"]["bloqueos"], 4)
        self.assertEqual(datos["por_modalidad"]["en_cuotas"]["bloqueos"], 0)
        self.assertIn("dermatologico", datos["conclusion"])

    def test_evaluar_dermatologico_pago_unico_es_riesgo_alto(self):
        datos = self.cliente.get("/evaluar?categoria=dermatologico&cuotas=1&monto_clp=25000").get_json()
        self.assertEqual(datos["nivel_riesgo"], "alto")
        self.assertEqual(datos["alternativas_en_cuotas"][0]["valor_cuota_aprox_clp"], 12500)

    def test_evaluar_en_cuotas_es_riesgo_bajo(self):
        datos = self.cliente.get("/evaluar?categoria=dermatologico&cuotas=3").get_json()
        self.assertEqual(datos["nivel_riesgo"], "bajo")

    def test_evaluar_sin_datos_suficientes(self):
        datos = self.cliente.get("/evaluar?categoria=otros").get_json()
        self.assertEqual(datos["nivel_riesgo"], "sin_datos")

    def test_evaluar_parametros_invalidos(self):
        self.assertEqual(self.cliente.get("/evaluar").status_code, 400)
        self.assertEqual(self.cliente.get("/evaluar?categoria=zapatos").status_code, 400)
        self.assertEqual(self.cliente.get("/evaluar?categoria=ropa&cuotas=99").status_code, 400)

    def test_evaluar_cambia_al_registrar_datos(self):
        for _ in range(3):
            self.assertEqual(self.cliente.post("/compras", json=dict(VALIDA, categoria="ropa", cuotas=1)).status_code, 201)
        # ropa en pago único: 1 compra sin bloqueo + 3 bloqueadas = 75 %
        datos = self.cliente.get("/evaluar?categoria=ropa&cuotas=1").get_json()
        self.assertEqual(datos["nivel_riesgo"], "alto")


class TestLimitePeticiones(BaseTest):
    config_extra = {"LIMITE_GENERAL": 5, "LIMITE_ESCRITURA": 2}

    def test_429_al_exceder_el_limite_general(self):
        codigos = [self.cliente.get("/").status_code for _ in range(7)]
        self.assertEqual(codigos[:5], [200] * 5)
        self.assertEqual(codigos[5:], [429, 429])
        r = self.cliente.get("/")
        self.assertIn("Retry-After", r.headers)
        self.assertIn("error", r.get_json())

    def test_429_en_escrituras(self):
        codigos = [self.cliente.post("/compras", json=VALIDA).status_code for _ in range(4)]
        self.assertEqual(codigos, [201, 201, 429, 429])


if __name__ == "__main__":
    unittest.main()
