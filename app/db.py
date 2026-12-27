import os

from dotenv import load_dotenv
from sqlmodel import Session, SQLModel, create_engine

load_dotenv()  # reads the .env file

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///twiggy.db")

if DATABASE_URL.startswith("postgres"):
    # Hosting sites give postgresql://..., SQLAlchemy also needs the driver name
    url = "postgresql+psycopg://" + DATABASE_URL.split("://", 1)[1]
    engine = create_engine(
        url,
        pool_pre_ping=True,  # reconnect if the database went to sleep
        connect_args={"prepare_threshold": None},  # needed for Neon's pooler
    )
else:
    engine = create_engine(DATABASE_URL)


def create_tables():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session