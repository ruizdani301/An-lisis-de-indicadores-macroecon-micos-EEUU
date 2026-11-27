import os

import requests


class FredClient:
    def __init__(
        self,
        url_metadatos,
        url_observaciones,
        api_key=None,
        realtime_start=None,
        file_type=None,
        requests_client=None,
    ):
        if not url_metadatos or not url_observaciones:
            raise ValueError("Deben configurarse url_metadatos y url_observaciones")

        self.url_metadatos = url_metadatos
        self.url_observaciones = url_observaciones
        self.api_key = api_key
        self.realtime_start = realtime_start
        self.file_type = file_type
        self.requests_client = requests_client or requests

    @classmethod
    def from_env(cls):
        return cls(
            url_metadatos=os.getenv("url_metadatos") or os.getenv("url"),
            url_observaciones=(
                os.getenv("url_observaciones") or os.getenv("url_observation")
            ),
            api_key=os.getenv("api_key"),
            realtime_start=os.getenv("real_time_start")
            or os.getenv("realtime_start"),
            file_type=os.getenv("file_type"),
        )

    def get_metadatos(self, serie_id):
        return self._get(self.url_metadatos, serie_id)

    def get_observaciones(self, serie_id):
        return self._get(self.url_observaciones, serie_id)

    def _get(self, url, serie_id):
        params = {"series_id": serie_id, "file_type": self.file_type or "json"}
        if self.api_key:
            params["api_key"] = self.api_key
        if self.realtime_start:
            params["realtime_start"] = self.realtime_start

        respuesta = self.requests_client.get(url, params=params, timeout=30)
        respuesta.raise_for_status()
        return respuesta.json()
