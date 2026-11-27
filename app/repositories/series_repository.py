from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.series import Series as SeriesModel

COLUMNAS_SERIE = (
    "serie_id",
    "realtime_start",
    "source",
    "description",
    "frequency",
    "units",
    "last_updated",
    "popularity",
)


class SeriesRepository:
    def __init__(self, session):
        self.session = session

    def has_data(self) -> bool:
        """Devuelve True si existe al menos un registro en dim_series."""
        stmt = select(SeriesModel.id).limit(1)
        resultado = self.session.execute(stmt).first()
        return resultado is not None

    def upsert_muchos(self, df):
        if df.empty:
            return {}

        registros = df.loc[:, list(COLUMNAS_SERIE)].to_dict(orient="records")
        stmt = pg_insert(SeriesModel).values(registros)
        actualizables = {
            columna: getattr(stmt.excluded, columna)
            for columna in COLUMNAS_SERIE
            if columna != "serie_id"
        }
        upsert = (
            stmt.on_conflict_do_update(index_elements=["serie_id"], set_=actualizables)
            .returning(SeriesModel.serie_id, SeriesModel.id)
        )
        return dict(self.session.execute(upsert).all())

