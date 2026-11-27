from app.clients.fred_client import FredClient
from app.config import Base, SessionLocal, engine
from app.models import etl_run_log, observation, series
from app.service.etl_orchestrator import EtlOrchestrator

SERIES_IDS = ["UNRATE", "CPIAUCSL", "FEDFUNDS", "DGS10", "GDP"]


def inicializar_bd():
    print("Creando tablas en la base de datos...")
    Base.metadata.create_all(bind=engine)
    print("¡Tablas creadas con éxito!")


def run():
    cliente = FredClient.from_env()
    with SessionLocal() as db:
        runs = EtlOrchestrator(db, cliente, SERIES_IDS).run()
        for run in runs:
            print(
                f"{run.serie_id}: {run.status} | "
                f"insertados={run.records_inserted} actualizados={run.records_updated} "
                f"rechazados={run.records_rejected}"
            )


if __name__ == "__main__":
    inicializar_bd()
    run()
