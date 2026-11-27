import os
import unittest
from datetime import date

from sqlalchemy import delete, func, select

from app.config import Base, SessionLocal, engine
from app.models import EtlRunLog, Observation, Series
from app.service.etl_orchestrator import EtlOrchestrator

FECHA_EJECUCION = date(2026, 11, 17)


class FakeClient:
    def get_metadatos(self, serie_id):
        return {
            "realtime_start": "2026-01-01",
            "realtime_end": "2026-01-31",
            "seriess": [
                {
                    "id": serie_id,
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                    "frequency": "Monthly",
                    "units": "Percent",
                    "last_updated": "2026-01-31 09:26:16-05",
                    "popularity": 1,
                    "notes": "Unemployment Rate",
                }
            ],
        }

    def get_observaciones(self, serie_id):
        return {
            "realtime_start": "2026-01-01",
            "realtime_end": "2026-01-31",
            "observations": [
                {
                    "date": "2026-01-01",
                    "value": "4.1",
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                },
                {
                    "date": "2026-01-02",
                    "value": "4.2",
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                },
            ],
        }


@unittest.skipUnless(
    os.getenv("RUN_DB_INTEGRATION"),
    "Requiere RUN_DB_INTEGRATION=1 y nombre_db=analisis_db_test",
)
class PostgresIntegrationTest(unittest.TestCase):
    def setUp(self):
        Base.metadata.create_all(bind=engine)
        self.session = SessionLocal()
        self.limpiar()

    def tearDown(self):
        self.limpiar()
        self.session.close()

    def limpiar(self):
        self.session.rollback()
        for modelo in (EtlRunLog, Observation, Series):
            self.session.execute(delete(modelo))
        self.session.commit()

    def test_orquestador_escribe_series_observaciones_y_log(self):
        runs = EtlOrchestrator(
            self.session,
            FakeClient(),
            ["UNRATE"],
            fecha_ejecucion=FECHA_EJECUCION,
        ).run()

        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0].status, "SUCCESS")
        serie = self.session.scalar(
            select(Series).where(Series.serie_id == "UNRATE")
        )
        self.assertIsNotNone(serie)
        observaciones = self.session.scalars(
            select(Observation).where(Observation.series_id == serie.id)
        ).all()
        self.assertEqual(len(observaciones), 2)
        self.assertEqual({obs.series_id for obs in observaciones}, {serie.id})
        self.assertEqual(
            {obs.realtime_end for obs in observaciones}, {FECHA_EJECUCION}
        )
        log = self.session.scalar(
            select(EtlRunLog).where(EtlRunLog.serie_id == "UNRATE")
        )
        self.assertEqual(log.status, "SUCCESS")

    def test_segunda_corrida_no_duplica_observaciones(self):
        orquestador = EtlOrchestrator(
            self.session,
            FakeClient(),
            ["UNRATE"],
            fecha_ejecucion=FECHA_EJECUCION,
        )
        orquestador.run()
        orquestador.run()

        total_series = self.session.scalar(
            select(func.count()).select_from(Series)
        )
        total_obs = self.session.scalar(
            select(func.count()).select_from(Observation)
        )
        total_logs = self.session.scalar(
            select(func.count()).select_from(EtlRunLog)
        )
        self.assertEqual(total_series, 1)
        self.assertEqual(total_obs, 2)
        self.assertEqual(total_logs, 2)


if __name__ == "__main__":
    unittest.main()
