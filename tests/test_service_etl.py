import unittest
from datetime import date, datetime
from unittest.mock import patch

import pandas as pd
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

from app.config import Base
from app.models import EtlRunLog, Observation, Series
from app.service.service_etl import EtlService


class EtlServiceTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)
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
        self.serie_uuid = serie.id

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    @staticmethod
    def fila(fecha, valor):
        return {
            "date": fecha,
            "value": valor,
            "realtime_start": "2026-01-01",
            "realtime_end": "2026-01-01",
        }

    def test_transformar_rechaza_no_numericos_y_deduplica(self):
        df = pd.DataFrame(
            [
                self.fila("2026-01-01", "1.5"),
                self.fila("2026-01-01", "1.7"),
                self.fila("2026-01-02", "."),
            ]
        )
        limpias, rechazadas = EtlService.transformar(df, self.serie_uuid)
        self.assertEqual(len(limpias), 1)
        self.assertEqual(limpias.iloc[0]["value"], 1.7)
        self.assertEqual(len(rechazadas), 1)

    def test_procesar_serie_registra_resumen_e_inserta(self):
        df = pd.DataFrame(
            [self.fila("2026-01-01", "1.5"), self.fila("2026-01-02", "1.7")]
        )
        run = EtlService(self.session).procesar_serie("UNRATE", self.serie_uuid, df)

        self.assertEqual(run.records_extracted, 2)
        self.assertEqual(run.records_transformed, 2)
        self.assertEqual(run.records_rejected, 0)
        self.assertEqual(run.records_inserted, 2)
        self.assertEqual(run.records_updated, 0)
        self.assertEqual(run.status, "SUCCESS")
        self.assertIsNotNone(run.end_time)
        total = self.session.scalar(select(func.count()).select_from(Observation))
        self.assertEqual(total, 2)
        series_ids = set(self.session.scalars(select(Observation.series_id)).all())
        self.assertEqual(series_ids, {self.serie_uuid})

    def test_segunda_corrida_cuenta_solo_valores_modificados(self):
        service = EtlService(self.session)
        service.procesar_serie("UNRATE", self.serie_uuid, pd.DataFrame([self.fila("2026-01-01", "1.5")]))
        run = service.procesar_serie(
            "UNRATE",
            self.serie_uuid,
            pd.DataFrame(
                [
                    self.fila("2026-01-01", "1.5"),
                    self.fila("2026-01-02", "2.0"),
                ]
            ),
        )

        self.assertEqual(run.records_inserted, 1)
        self.assertEqual(run.records_updated, 0)

    def test_valor_modificado_cuenta_como_actualizado(self):
        service = EtlService(self.session)
        service.procesar_serie("UNRATE", self.serie_uuid, pd.DataFrame([self.fila("2026-01-01", "1.5")]))
        run = service.procesar_serie(
            "UNRATE", self.serie_uuid, pd.DataFrame([self.fila("2026-01-01", "1.9")])
        )

        self.assertEqual(run.records_inserted, 0)
        self.assertEqual(run.records_updated, 1)
        valor = self.session.scalar(
            select(Observation.value).where(Observation.date == date(2026, 1, 1))
        )
        self.assertEqual(valor, 1.9)

    def test_corrida_fallida_deja_log_con_error(self):
        df = pd.DataFrame([{"date": "2026-01-01"}])

        run = EtlService(self.session).procesar_serie("UNRATE", self.serie_uuid, df)

        self.assertEqual(run.status, "FAILED")
        self.assertIsNotNone(run.error_message)
        total = self.session.scalar(select(func.count()).select_from(EtlRunLog))
        self.assertEqual(total, 1)


    def test_procesar_serie_recibe_uuid_directo(self):
        df = pd.DataFrame([self.fila("2026-01-01", "1.5")])

        run = EtlService(self.session).procesar_serie("UNRATE", self.serie_uuid, df)

        self.assertEqual(run.status, "SUCCESS")
        series_ids = set(self.session.scalars(select(Observation.series_id)).all())
        self.assertEqual(series_ids, {self.serie_uuid})

    def test_cargar_no_consulta_dim_series_cuando_recibe_uuid(self):
        df = pd.DataFrame([self.fila("2026-01-01", "1.5")])
        limpias, _ = EtlService.transformar(df, self.serie_uuid)

        insertados, actualizados = EtlService(self.session).cargar(
            limpias, self.serie_uuid
        )

        self.assertEqual((insertados, actualizados), (1, 0))
        self.assertEqual(
            set(self.session.scalars(select(Observation.series_id)).all()),
            {self.serie_uuid},
        )


    def test_registrar_fallo_guarda_log_sin_observaciones(self):
        run = EtlService(self.session).registrar_fallo(
            "UNRATE", RuntimeError("API caida")
        )

        self.assertEqual(run.status, "FAILED")
        self.assertIn("API caida", run.error_message)
        self.assertIsNotNone(run.end_time)
        total = self.session.scalar(select(func.count()).select_from(EtlRunLog))
        self.assertEqual(total, 1)

    def test_cargar_divide_consultas_e_inserts_en_lotes(self):
        filas = [self.fila(f"2026-{mes:02d}-01", str(mes)) for mes in range(1, 8)]
        limpias, _ = EtlService.transformar(pd.DataFrame(filas), self.serie_uuid)
        sentencias = []

        def registrar(conn, cursor, statement, parameters, context, executemany):
            sentencias.append(statement.lstrip().split(" ", 1)[0])

        event.listen(self.engine, "before_cursor_execute", registrar)
        try:
            with patch.object(EtlService, "LOTE", 3):
                insertados, actualizados = EtlService(self.session).cargar(
                    limpias, self.serie_uuid
                )
        finally:
            event.remove(self.engine, "before_cursor_execute", registrar)

        self.assertEqual((insertados, actualizados), (7, 0))
        self.assertEqual(sentencias.count("SELECT"), 3)
        self.assertEqual(sentencias.count("INSERT"), 3)


if __name__ == "__main__":
    unittest.main()
