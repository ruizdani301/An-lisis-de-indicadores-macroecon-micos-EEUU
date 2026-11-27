import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as main
from app.config import Base
from app.models import EtlRunLog


class FakeOrchestrator:
    def __init__(self, session, client, series_ids):
        self.session = session

    def run(self):
        resultado = EtlRunLog(
            serie_id="UNRATE",
            status="SUCCESS",
            start_time=datetime(2026, 1, 1),
            records_extracted=10,
            records_transformed=8,
            records_inserted=8,
            records_rejected=0,
        )
        self.session.add(resultado)
        self.session.commit()
        return [resultado]


class MainRunTest(unittest.TestCase):
    def test_run_imprime_resumen_con_la_sesion_cerrada(self):
        motor = create_engine("sqlite://")
        Base.metadata.create_all(motor)
        fabrica = sessionmaker(bind=motor)

        with (
            patch.object(main, "SessionLocal", fabrica),
            patch.object(main, "EtlOrchestrator", FakeOrchestrator),
            patch.object(main.FredClient, "from_env", return_value=object()),
        ):
            salida = io.StringIO()
            with redirect_stdout(salida):
                main.run()

        self.assertIn("UNRATE: SUCCESS", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
