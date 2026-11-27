# database.py — SQLAlchemy engine & session setup for HMS Project
from pathlib import Path

# To swap to MySQL, replace DATABASE_URL with:
# DATABASE_URL = "mysql+pymysql://<user>:<password>@<host>/<dbname>"

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DB_PATH = Path(__file__).resolve().parent / "hms.db"
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
