from datetime import date

import pandas as pd

from app.repositories.series_repository import SeriesRepository
from app.service.service_etl import EtlService
from app.service.service_serie import SerieService


class EtlOrchestrator:
    def __init__(self, session, client, series_ids, fecha_ejecucion=None):
        self.session = session
        self.client = client
        self.series_ids = series_ids
        self.fecha_ejecucion = fecha_ejecucion or date.today()
        self.serie_service = SerieService(session)
        self.etl_service = EtlService(session)
        self.series_repo = SeriesRepository(session)

    def run(self):
        dataframes = [
            self.serie_service.read_data_new(self.client.get_metadatos(serie_id))
            for serie_id in self.series_ids
        ]
        df_series = (
            pd.concat(dataframes, ignore_index=True)
            if dataframes
            else pd.DataFrame()
        )
        ids = self.series_repo.upsert_muchos(df_series)
        self.session.commit()

        runs = []
        for serie_id in self.series_ids:
            try:
                df_observaciones = self.serie_service.read_observaciones(
                    self.client.get_observaciones(serie_id),
                    fecha_ejecucion=self.fecha_ejecucion,
                )
                runs.append(
                    self.etl_service.procesar_serie(
                        serie_id, ids[serie_id], df_observaciones
                    )
                )
            except Exception as error:
                runs.append(self.etl_service.registrar_fallo(serie_id, error))
        return runs
