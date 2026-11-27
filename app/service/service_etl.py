from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.etl_run_log import EtlRunLog
from app.models.observation import Observation


class EtlService:
    LOTE = 1000

    def __init__(self, session):
        self.session = session

    def procesar_serie(self, serie_id, series_uuid, df_raw):
        run = EtlRunLog(
            serie_id=serie_id,
            start_time=self._now(),
            status="RUNNING",
        )
        self.session.add(run)
        self.session.flush()

        try:
            with self.session.begin_nested():
                run.records_extracted = len(df_raw)
                limpias, rechazadas = self.transformar(df_raw, series_uuid)
                run.records_rejected = len(rechazadas)
                run.records_transformed = len(limpias)
                run.records_inserted, run.records_updated = self.cargar(
                    limpias, series_uuid
                )
            run.status = "SUCCESS"
        except Exception as exc:
            run.status = "FAILED"
            run.error_message = str(exc)[:2000]
        finally:
            run.end_time = self._now()
            self.session.commit()

        return run

    @staticmethod
    def transformar(df_raw, series_uuid):
        requeridas = {"date", "value", "realtime_start", "realtime_end"}
        faltantes = requeridas.difference(df_raw.columns)
        if faltantes:
            raise ValueError(f"Columnas faltantes en la respuesta de FRED: {sorted(faltantes)}")

        df = df_raw.copy()
        df["series_id"] = series_uuid
        for columna in ("date", "realtime_start", "realtime_end"):
            df[columna] = pd.to_datetime(df[columna], errors="coerce").dt.date
        df["value"] = pd.to_numeric(df["value"], errors="coerce")

        validas = df[list(requeridas)].notna().all(axis=1)
        rechazadas = df.loc[~validas]
        limpias = (
            df.loc[validas, ["series_id", "realtime_start", "realtime_end", "date", "value"]]
            .drop_duplicates(subset=["series_id", "date"], keep="last")
        )
        return limpias, rechazadas

    def cargar(self, df, series_uuid):
        if df.empty:
            return 0, 0

        registros = df.to_dict(orient="records")
        claves = [(fila["series_id"], fila["date"]) for fila in registros]
        anteriores = {}
        for inicio in range(0, len(claves), self.LOTE):
            lote_claves = claves[inicio : inicio + self.LOTE]
            anteriores.update(
                {
                    (fila.series_id, fila.date): fila.value
                    for fila in self.session.execute(
                        select(Observation.series_id, Observation.date, Observation.value).where(
                            tuple_(Observation.series_id, Observation.date).in_(lote_claves)
                        )
                    )
                }
            )
        valores = {(fila["series_id"], fila["date"]): fila["value"] for fila in registros}
        insertados = sum(1 for clave in valores if clave not in anteriores)
        actualizados = sum(
            1
            for clave, valor in valores.items()
            if clave in anteriores and anteriores[clave] != valor
        )

        for inicio in range(0, len(registros), self.LOTE):
            lote = registros[inicio : inicio + self.LOTE]
            stmt = pg_insert(Observation).values(lote)
            upsert = stmt.on_conflict_do_update(
                index_elements=["series_id", "date"],
                set_={
                    "value": stmt.excluded.value,
                    "realtime_start": stmt.excluded.realtime_start,
                    "realtime_end": stmt.excluded.realtime_end,
                },
            ).returning(Observation.id)
            self.session.scalars(upsert).all()

        return insertados, actualizados

    def registrar_fallo(self, serie_id, error):
        ahora = self._now()
        run = EtlRunLog(
            serie_id=serie_id,
            start_time=ahora,
            end_time=ahora,
            status="FAILED",
            records_extracted=0,
            records_transformed=0,
            records_inserted=0,
            records_updated=0,
            records_rejected=0,
            error_message=str(error)[:2000],
        )
        self.session.add(run)
        self.session.commit()
        return run

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).replace(tzinfo=None)
