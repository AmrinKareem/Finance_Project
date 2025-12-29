from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import settings


def build_connection_string() -> str:
    # Matches your original style: mssql+pyodbc://user:pass@host/db?driver=...
    driver = settings.DB_DRIVER.replace(" ", "+")
    return (
        f"mssql+pyodbc://{settings.DB_USER}:{settings.DB_PASSWORD}"
        f"@{settings.DB_HOST}/{settings.DB_NAME}?driver={driver}"
    )


engine = create_engine(build_connection_string(), pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@contextmanager
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
