"""Configuração da engine e sessão SQLAlchemy."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Classe base declarativa para os modelos ORM."""


def create_engine_and_sessionmaker(database_url: str) -> tuple[Engine, sessionmaker[Session]]:
    """Cria a engine SQLAlchemy e a fábrica de sessões."""
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args, future=True)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, session_factory


def init_db(engine: Engine) -> None:
    """Cria todas as tabelas no banco de dados caso ainda não existam."""
    Base.metadata.create_all(bind=engine)
