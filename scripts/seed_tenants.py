"""Popula tenants de exemplo no banco de dados para demonstração de reuso."""

from notify.config import Settings
from notify.domain.entities import Tenant
from notify.infrastructure.persistence.database import create_engine_and_sessionmaker, init_db
from notify.infrastructure.persistence.sqlite_repository import SQLiteNotificationRepository

DEMO_TENANTS = [
    ("demo", "demo-api-key"),
    ("ecommerce", "ecommerce-api-key"),
    ("school", "school-api-key"),
]


def seed() -> None:
    """Cria os tenants de exemplo caso ainda não existam."""
    settings = Settings()
    engine, session_factory = create_engine_and_sessionmaker(settings.database_url)
    init_db(engine)
    repo = SQLiteNotificationRepository(session_factory)

    for name, api_key in DEMO_TENANTS:
        if repo.get_tenant_by_api_key(api_key) is None:
            repo.save_tenant(Tenant(name=name, api_key=api_key))
            print(f"[seed] Tenant criado: name={name!r}, api_key={api_key!r}")
        else:
            print(f"[seed] Tenant já existe: name={name!r}, api_key={api_key!r}")

    engine.dispose()


if __name__ == "__main__":
    seed()
