from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
import os
from dotenv import load_dotenv

# Carga las variables del archivo .env al entorno
load_dotenv()

usuario = os.getenv("usuario")
password = os.getenv("password")
host = os.getenv("host")


def obtener_puerto():
    return os.getenv("puerto", "5432")


puerto = obtener_puerto()
nombre_db = os.getenv("nombre_db")

cadena_conexion = f"postgresql+psycopg://{usuario}:{password}@{host}:{puerto}/{nombre_db}"

# Crear el motor de base de datos
engine = create_engine(cadena_conexion, echo=True)

# 3. Crear la fábrica de sesiones (para hacer consultas más adelante)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Clase Base para los modelos
class Base(DeclarativeBase):
    pass
