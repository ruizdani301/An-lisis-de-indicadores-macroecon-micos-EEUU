import logging
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, select

logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

from app.clients.fred_client import FredClient
from app.config import Base, SessionLocal, engine
from app.models import EtlRunLog, Observation, Series
from app.service.etl_orchestrator import EtlOrchestrator

SERIE_ID = "UNRATE"


class ClienteCacheado:
    def __init__(self, metadatos, observaciones):
        self.metadatos = metadatos
        self.observaciones = observaciones

    def get_metadatos(self, serie_id):
        return self.metadatos

    def get_observaciones(self, serie_id):
        return self.observaciones


def conteos(session):
    return {
        "series": session.scalar(select(func.count()).select_from(Series)),
        "observaciones": session.scalar(
            select(func.count()).select_from(Observation)
        ),
        "logs": session.scalar(select(func.count()).select_from(EtlRunLog)),
    }


def main():
    fecha_ejecucion = date.today()
    Base.metadata.create_all(bind=engine)

    cliente_real = FredClient.from_env()
    metadatos = cliente_real.get_metadatos(SERIE_ID)
    observaciones = cliente_real.get_observaciones(SERIE_ID)

    print(f"FRED metadatos: {len(metadatos.get('seriess', []))} serie(s)")
    print(
        "FRED observaciones: "
        f"{len(observaciones.get('observations', []))} fila(s)"
    )
    if not metadatos.get("seriess") or not observaciones.get("observations"):
        raise SystemExit("FRED devolvió payloads vacíos")

    cliente = ClienteCacheado(metadatos, observaciones)

    with SessionLocal() as session:
        for modelo in (EtlRunLog, Observation, Series):
            session.execute(delete(modelo))
        session.commit()

        primera = EtlOrchestrator(
            session, cliente, [SERIE_ID], fecha_ejecucion=fecha_ejecucion
        ).run()
        tras_primera = conteos(session)
        segunda = EtlOrchestrator(
            session, cliente, [SERIE_ID], fecha_ejecucion=fecha_ejecucion
        ).run()
        tras_segunda = conteos(session)
        serie = session.scalar(
            select(Series).where(Series.serie_id == SERIE_ID)
        )
        uuid_serie = serie.id if serie else None
        estados = [run.status for run in primera + segunda]
        fechas_realtime_end = session.scalars(
            select(Observation.realtime_end).distinct()
        ).all()

    print(f"UUID de {SERIE_ID}: {uuid_serie}")
    print(f"Estados de corrida: {estados}")
    print(f"Fecha de ejecución registrada: {fechas_realtime_end}")
    print(f"BD tras 1ª corrida: {tras_primera}")
    print(f"BD tras 2ª corrida: {tras_segunda}")

    assert estados == ["SUCCESS", "SUCCESS"], estados
    assert tras_primera["series"] == 1, tras_primera
    assert tras_primera["observaciones"] > 0, tras_primera
    assert tras_primera["logs"] == 1, tras_primera
    assert tras_segunda["series"] == tras_primera["series"], tras_segunda
    assert (
        tras_segunda["observaciones"] == tras_primera["observaciones"]
    ), tras_segunda
    assert tras_segunda["logs"] == 2, tras_segunda
    assert set(fechas_realtime_end) == {fecha_ejecucion}, fechas_realtime_end
    print("SMOKE OK")


if __name__ == "__main__":
    main()
