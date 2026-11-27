import unittest
from datetime import date

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

import app.models
from app.config import Base
from app.models import EtlRunLog, Observation, Series
from app.service.etl_orchestrator import EtlOrchestrator


class FakeClient:
    def __init__(self, series_ids, fallar_observaciones=None):
        self.series_ids = series_ids
        self.fallar_observaciones = fallar_observaciones
        self.llamadas = []

    def get_metadatos(self, serie_id):
        self.llamadas.append(("metadatos", serie_id))
        return {
            "realtime_start": "2026-01-01",
            "realtime_end": "2026-01-31",
            "seriess": [
                {
                    "id": serie_id,
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                    "frequency": "M",
                    "units": "Percent",
                    "last_updated": "2026-01-31 09:26:16-05",
                    "popularity": 1,
                    "notes": serie_id,
                }
            ],
        }

    def get_observaciones(self, serie_id):
        self.llamadas.append(("observaciones", serie_id))
        if serie_id == self.fallar_observaciones:
            raise RuntimeError("API caida")
        return {
            "realtime_start": "2026-01-01",
            "realtime_end": "2026-01-31",
            "observations": [
                {
                    "date": "2026-01-01",
                    "value": "1.5",
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                },
                {
                    "date": "2026-01-02",
                    "value": "1.7",
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                },
            ],
        }


class EtlOrchestratorTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)
        self.series_ids = ["UNRATE", "GDP"]

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_carga_metadatos_en_bloque_y_observaciones_por_serie(self):
        client = FakeClient(self.series_ids)

        runs = EtlOrchestrator(self.session, client, self.series_ids).run()

        self.assertEqual(
            client.llamadas,
            [
                ("metadatos", "UNRATE"),
                ("metadatos", "GDP"),
                ("observaciones", "UNRATE"),
                ("observaciones", "GDP"),
            ],
        )
        self.assertEqual(
            self.session.scalar(select(func.count()).select_from(Series)), 2
        )
        self.assertEqual(
            self.session.scalar(select(func.count()).select_from(Observation)), 4
        )
        self.assertEqual([run.status for run in runs], ["SUCCESS", "SUCCESS"])
        self.assertEqual(
            self.session.scalar(select(func.count()).select_from(EtlRunLog)), 2
        )
        xml = self.session.scalar(
            select(Series.id).where(Series.serie_id == "GDP")
        )
        observaciones_gdp = self.session.scalars(
            select(Observation.series_id).join(
                Series, Observation.series_id == Series.id
            ).where(Series.serie_id == "GDP")
        ).all()
        self.assertEqual(set(observaciones_gdp), {xml})

    def test_realtime_end_es_la_fecha_de_ejecucion(self):
        fecha_ejecucion = date(2026, 11, 17)
        client = FakeClient(self.series_ids)

        EtlOrchestrator(
            self.session,
            client,
            self.series_ids,
            fecha_ejecucion=fecha_ejecucion,
        ).run()

        fechas = self.session.scalars(
            select(Observation.realtime_end).distinct()
        ).all()
        self.assertEqual(set(fechas), {fecha_ejecucion})

    def test_fallo_de_observaciones_no_afecta_otras_series(self):
        client = FakeClient(self.series_ids, fallar_observaciones="GDP")

        runs = EtlOrchestrator(self.session, client, self.series_ids).run()

        self.assertEqual([run.status for run in runs], ["SUCCESS", "FAILED"])
        observaciones = self.session.scalars(
            select(Series.serie_id)
            .join(Observation, Observation.series_id == Series.id)
            .distinct()
        ).all()
        self.assertEqual(set(observaciones), {"UNRATE"})


if __name__ == "__main__":
    unittest.main()
