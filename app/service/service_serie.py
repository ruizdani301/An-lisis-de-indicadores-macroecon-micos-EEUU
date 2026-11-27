from datetime import date

import pandas as pd

from app.repositories.series_repository import SeriesRepository

COLUMNAS_SERIE = [
    "serie_id",
    "realtime_start",
    "realtime_end",
    "source",
    "description",
    "frequency",
    "units",
    "last_updated",
    "popularity",
]

COLUMNAS_OBSERVACION = ["date", "value", "realtime_start", "realtime_end"]


class SerieService:
    def __init__(self, session):
        self.session = session
        self.series_repo = SeriesRepository(session)

    def validateInfo(self) -> bool:
        return self.series_repo.has_data()
    
    def read_data_new(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get("seriess"), list):
            raise ValueError("La respuesta de FRED no contiene una lista 'seriess'")

        registros = pd.json_normalize(payload["seriess"])
        if registros.empty:
            return pd.DataFrame(columns=COLUMNAS_SERIE)

        for columna in ("realtime_start", "realtime_end"):
            if columna not in registros.columns:
                registros[columna] = payload.get(columna)
            else:
                registros[columna] = registros[columna].fillna(payload.get(columna))

        obligatorios = (
            "id", "frequency", "units", "last_updated",
            "realtime_start", "realtime_end",
        )
        faltantes = [campo for campo in obligatorios if campo not in registros.columns]
        if faltantes:
            raise ValueError(f"Faltan campos obligatorios en la respuesta de FRED: {faltantes}")
        vacios = [campo for campo in obligatorios if registros[campo].isna().any()]
        if vacios:
            raise ValueError(f"Campos obligatorios vacíos: {vacios}")

        fechas = {
            "realtime_start": pd.to_datetime(registros["realtime_start"], errors="coerce"),
            "realtime_end": pd.to_datetime(registros["realtime_end"], errors="coerce"),
            "last_updated": pd.to_datetime(registros["last_updated"], errors="coerce", utc=True),
        }
        invalidas = [campo for campo, valores in fechas.items() if valores.isna().any()]
        if invalidas:
            raise ValueError(f"Fechas inválidas en la respuesta de FRED: {invalidas}")

        serie_id = registros["id"].astype(str).str.strip()
        if (serie_id == "").any():
            raise ValueError("El campo 'id' de la serie está vacío")

        notas = registros["notes"] if "notes" in registros else pd.Series([""] * len(registros))
        popularidad = (
            registros["popularity"]
            if "popularity" in registros
            else pd.Series([None] * len(registros))
        )
        popularity = pd.to_numeric(popularidad, errors="coerce")

        return (
            pd.DataFrame({
                "serie_id": serie_id,
                "realtime_start": fechas["realtime_start"].dt.date,
                "realtime_end": fechas["realtime_end"].dt.date,
                "source": "FRED",
                "description": notas.fillna("").astype(str).str.strip(),
                "frequency": registros["frequency"].astype(str).str.strip(),
                "units": registros["units"].astype(str).str.strip(),
                "last_updated": fechas["last_updated"].dt.tz_localize(None),
                "popularity": popularity.apply(
                    lambda valor: int(valor) if pd.notna(valor) else None
                ),
            })[COLUMNAS_SERIE]
            .sort_values(["realtime_start", "realtime_end"])
            .drop_duplicates("serie_id", keep="last")
            .reset_index(drop=True)
        )

    def read_observaciones(self, payload, fecha_ejecucion=None):
        if not isinstance(payload, dict) or not isinstance(
            payload.get("observations"), list
        ):
            raise ValueError("La respuesta de FRED no contiene una lista 'observations'")

        df = pd.json_normalize(payload["observations"])
        if df.empty:
            return pd.DataFrame(columns=COLUMNAS_OBSERVACION)

        if "realtime_start" not in df.columns:
            df["realtime_start"] = payload.get("realtime_start")
        else:
            df["realtime_start"] = df["realtime_start"].fillna(
                payload.get("realtime_start")
            )

        for columna in ("date", "realtime_start"):
            df[columna] = pd.to_datetime(df[columna], errors="coerce").dt.date
        df["realtime_end"] = fecha_ejecucion or date.today()
        df["value"] = pd.to_numeric(df["value"], errors="coerce")

        return df[COLUMNAS_OBSERVACION]

    def read_data_update(self, url):
        pass

        