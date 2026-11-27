import unittest
from datetime import date, datetime
from uuid import UUID

import pandas as pd
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

import app.models
from app.config import Base
from app.models.series import Series
from app.repositories.series_repository import SeriesRepository


class SeriesRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)
        self.repo = SeriesRepository(self.session)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    @staticmethod
    def fila(serie_id, popularity=1):
        return {
            "serie_id": serie_id,
            "realtime_start": date(2026, 1, 1),
            "realtime_end": date(2026, 1, 1),
            "source": "FRED",
            "description": "desc",
            "frequency": "M",
            "units": "Percent",
            "last_updated": datetime(2026, 1, 1),
            "popularity": popularity,
        }

    def test_varias_series_pueden_compartir_realtime_start(self):
        for serie_id in ("UNRATE", "GDP"):
            fila = self.fila(serie_id)
            del fila["realtime_end"]
            self.session.add(Series(**fila))
        self.session.commit()

        total = self.session.scalar(select(func.count()).select_from(Series))
        self.assertEqual(total, 2)

    def test_upsert_muchos_devuelve_uuid_por_serie_id(self):
        df = pd.DataFrame([self.fila("UNRATE"), self.fila("GDP")])

        ids = self.repo.upsert_muchos(df)

        self.assertEqual(set(ids), {"UNRATE", "GDP"})
        self.assertIsInstance(ids["UNRATE"], UUID)
        self.assertIsInstance(ids["GDP"], UUID)
        total = self.session.scalar(select(func.count()).select_from(Series))
        self.assertEqual(total, 2)

    def test_upsert_muchos_es_idempotente_y_conserva_uuid(self):
        df = pd.DataFrame([self.fila("UNRATE", popularity=1)])
        primeros = self.repo.upsert_muchos(df)

        segundos = self.repo.upsert_muchos(
            pd.DataFrame([self.fila("UNRATE", popularity=9)])
        )

        self.assertEqual(segundos["UNRATE"], primeros["UNRATE"])
        total = self.session.scalar(select(func.count()).select_from(Series))
        self.assertEqual(total, 1)
        popularidad = self.session.scalar(
            select(Series.popularity).where(Series.serie_id == "UNRATE")
        )
        self.assertEqual(popularidad, 9)


if __name__ == "__main__":
    unittest.main()
