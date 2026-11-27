import unittest
from datetime import date, datetime
from uuid import UUID

import pandas as pd
from sqlalchemy import Text, create_engine
from sqlalchemy.orm import Session

from app.config import Base
from app.models.series import Series
from app.service.service_serie import SerieService


class SeriesModelTest(unittest.TestCase):
    def test_description_acepta_notas_largas_de_fred(self):
        columna = Series.__table__.c.description
        self.assertIsInstance(columna.type, Text)
        self.assertIsNone(columna.type.length)


class SerieServiceValidateInfoTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_returns_false_when_dim_series_is_empty(self):
        service = SerieService(session=self.session)
        self.assertIs(service.validateInfo(), False)

    def test_returns_true_when_dim_series_has_a_row(self):
        self.session.add(
            Series(
                serie_id="UNRATE",
                realtime_start=date(2026, 1, 1),
                source="FRED",
                description="Unemployment Rate",
                frequency="M",
                units="Percent",
                last_updated=datetime(2026, 1, 1),
            )
        )
        self.session.commit()
        service = SerieService(session=self.session)
        self.assertIs(service.validateInfo(), True)

    def test_serie_id_es_uuid_generado_al_insertar(self):
        serie = Series(
            serie_id="UNRATE",
            realtime_start=date(2026, 1, 1),
            source="FRED",
            description="Unemployment Rate",
            frequency="M",
            units="Percent",
            last_updated=datetime(2026, 1, 1),
        )
        self.session.add(serie)
        self.session.commit()

        self.assertIsInstance(serie.id, UUID)


class SerieServiceReadDataNewTest(unittest.TestCase):
    @staticmethod
    def payload():
        return {
            "realtime_start": "2013-08-14",
            "realtime_end": "2013-08-14",
            "seriess": [
                {
                    "id": "GNPCA",
                    "realtime_start": "2013-08-14",
                    "realtime_end": "2013-08-14",
                    "title": "Real Gross National Product",
                    "observation_start": "1929-01-01",
                    "observation_end": "2012-01-01",
                    "frequency": "Annual",
                    "frequency_short": "A",
                    "units": "Billions of Chained 2009 Dollars",
                    "units_short": "Bil. of Chn. 2009 $",
                    "seasonal_adjustment": "Not Seasonally Adjusted",
                    "seasonal_adjustment_short": "NSA",
                    "last_updated": "2013-07-31 09:26:16-05",
                    "popularity": 39,
                    "notes": "BEA Account Code: A001RX1",
                }
            ],
        }

    def test_read_data_new_aplanay_mapea_campos(self):
        df = SerieService(session=None).read_data_new(self.payload())

        self.assertEqual(len(df), 1)
        fila = df.iloc[0]
        self.assertEqual(fila["serie_id"], "GNPCA")
        self.assertNotIn("series_name", df.columns)
        self.assertEqual(fila["description"], "BEA Account Code: A001RX1")
        self.assertEqual(fila["source"], "FRED")
        self.assertEqual(fila["frequency"], "Annual")
        self.assertEqual(fila["popularity"], 39)
        self.assertIsInstance(fila["realtime_start"], date)
        self.assertIsInstance(fila["last_updated"], datetime)
        self.assertEqual(fila["last_updated"].hour, 14)

    def test_read_data_new_toma_realtime_de_la_raiz_si_falta_en_la_serie(self):
        payload = self.payload()
        del payload["seriess"][0]["realtime_start"]
        del payload["seriess"][0]["realtime_end"]

        fila = SerieService(session=None).read_data_new(payload).iloc[0]

        self.assertEqual(fila["realtime_start"], date(2013, 8, 14))
        self.assertEqual(fila["realtime_end"], date(2013, 8, 14))

    def test_read_data_new_normaliza_notes_nulo_y_popularity_ausente(self):
        payload = self.payload()
        payload["seriess"][0]["notes"] = None
        del payload["seriess"][0]["popularity"]

        fila = SerieService(session=None).read_data_new(payload).iloc[0]

        self.assertEqual(fila["description"], "")
        self.assertIsNone(fila["popularity"])

    def test_read_data_new_con_vintages_repetidos_conserva_solo_el_vigente(self):
        payload = self.payload()
        base = payload["seriess"][0]
        payload["seriess"] = [
            dict(
                base,
                realtime_start="2023-01-01",
                realtime_end="2025-01-06",
                notes="Vintage antiguo",
            ),
            dict(
                base,
                realtime_start="2025-01-07",
                realtime_end="2025-07-23",
                notes="Vintage intermedio",
            ),
            dict(
                base,
                realtime_start="2025-07-24",
                realtime_end="9999-12-31",
                notes="Vintage vigente",
            ),
        ]

        df = SerieService(session=None).read_data_new(payload)

        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]["realtime_start"], date(2025, 7, 24))
        self.assertEqual(df.iloc[0]["description"], "Vintage vigente")

    def test_read_data_new_falla_si_falta_campo_obligatorio(self):
        payload = self.payload()
        del payload["seriess"][0]["units"]

        with self.assertRaises(ValueError):
            SerieService(session=None).read_data_new(payload)

    def test_read_data_new_falla_si_no_hay_seriess(self):
        with self.assertRaises(ValueError):
            SerieService(session=None).read_data_new({"realtime_start": "2013-08-14"})

    def test_read_data_new_con_respuesta_vacia_devuelve_dataframe_vacio(self):
        df = SerieService(session=None).read_data_new({"seriess": []})

        self.assertTrue(df.empty)
        self.assertIn("serie_id", df.columns)


    def test_read_observaciones_normaliza_filas_y_valores_faltantes(self):
        payload = {
            "realtime_start": "2026-01-01",
            "realtime_end": "2026-01-31",
            "observations": [
                {
                    "date": "2026-01-01",
                    "value": "1.5",
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2026-01-31",
                },
                {"date": "2026-01-02", "value": "."},
            ],
        }

        df = SerieService(session=None).read_observaciones(
            payload, fecha_ejecucion=date(2026, 1, 31)
        )

        self.assertEqual(
            list(df.columns), ["date", "value", "realtime_start", "realtime_end"]
        )
        self.assertEqual(len(df), 2)
        self.assertIsInstance(df.iloc[0]["date"], date)
        self.assertEqual(df.iloc[0]["value"], 1.5)
        self.assertTrue(pd.isna(df.iloc[1]["value"]))
        self.assertEqual(df.iloc[1]["realtime_start"], date(2026, 1, 1))
        self.assertEqual(df.iloc[1]["realtime_end"], date(2026, 1, 31))

    def test_read_observaciones_ignora_realtime_end_de_fred(self):
        payload = {
            "realtime_start": "2026-01-01",
            "realtime_end": "2013-08-14",
            "observations": [
                {
                    "date": "2026-01-01",
                    "value": "1.5",
                    "realtime_start": "2026-01-01",
                    "realtime_end": "2013-08-14",
                }
            ],
        }
        fecha_ejecucion = date(2026, 11, 17)

        df = SerieService(session=None).read_observaciones(
            payload, fecha_ejecucion=fecha_ejecucion
        )

        self.assertEqual(set(df["realtime_end"]), {fecha_ejecucion})
        self.assertEqual(df.iloc[0]["realtime_start"], date(2026, 1, 1))


if __name__ == "__main__":
    unittest.main()
