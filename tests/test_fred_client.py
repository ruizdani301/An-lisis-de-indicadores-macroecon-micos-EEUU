import os
import unittest
from unittest.mock import patch

from app.clients.fred_client import FredClient


class FakeResponse:
    def json(self):
        return {"ok": True}

    def raise_for_status(self):
        return None


class FakeRequests:
    def __init__(self):
        self.llamadas = []

    def get(self, url, params=None, timeout=None):
        self.llamadas.append((url, params, timeout))
        return FakeResponse()


class FredClientTest(unittest.TestCase):
    def setUp(self):
        self.requests_client = FakeRequests()
        self.client = FredClient(
            url_metadatos="https://example.test/fred/series",
            url_observaciones="https://example.test/fred/series/observations",
            api_key="clave",
            realtime_start="2026-01-01",
            requests_client=self.requests_client,
        )
        self.params_esperados = {
            "series_id": "UNRATE",
            "file_type": "json",
            "api_key": "clave",
            "realtime_start": "2026-01-01",
        }

    def test_get_metadatos_envia_parametros_a_url_base(self):
        payload = self.client.get_metadatos("UNRATE")

        self.assertEqual(payload, {"ok": True})
        self.assertEqual(
            self.requests_client.llamadas,
            [
                (
                    "https://example.test/fred/series",
                    self.params_esperados,
                    30,
                )
            ],
        )

    def test_get_observaciones_envia_parametros_por_serie(self):
        self.client.get_observaciones("GDP")

        self.assertEqual(
            self.requests_client.llamadas[0],
            (
                "https://example.test/fred/series/observations",
                {**self.params_esperados, "series_id": "GDP"},
                30,
            ),
        )

    def test_from_env_usa_las_claves_reales_del_env(self):
        entorno = {
            "url": "https://api.stlouisfed.org/fred/series",
            "url_observation": "https://api.stlouisfed.org/fred/series/observations",
            "api_key": "clave-real",
            "realtime_start": "2025-01-01",
            "file_type": "json",
        }
        with patch.dict(os.environ, entorno, clear=True):
            cliente = FredClient.from_env()

        self.assertEqual(
            cliente.url_metadatos, "https://api.stlouisfed.org/fred/series"
        )
        self.assertEqual(
            cliente.url_observaciones,
            "https://api.stlouisfed.org/fred/series/observations",
        )
        self.assertEqual(cliente.api_key, "clave-real")
        self.assertEqual(cliente.realtime_start, "2025-01-01")

    def test_from_env_toma_file_type_del_entorno(self):
        entorno = {
            "url": "https://api.stlouisfed.org/fred/series",
            "url_observation": "https://api.stlouisfed.org/fred/series/observations",
            "api_key": "clave-real",
            "realtime_start": "2025-01-01",
            "file_type": "xml",
        }
        with patch.dict(os.environ, entorno, clear=True), patch(
            "app.clients.fred_client.requests.get", return_value=FakeResponse()
        ) as get:
            FredClient.from_env().get_observaciones("GDP")

        self.assertEqual(
            get.call_args.kwargs["params"],
            {
                "series_id": "GDP",
                "file_type": "xml",
                "api_key": "clave-real",
                "realtime_start": "2025-01-01",
            },
        )


if __name__ == "__main__":
    unittest.main()
