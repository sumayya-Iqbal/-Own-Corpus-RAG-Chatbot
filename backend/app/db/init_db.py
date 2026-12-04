from sqlalchemy import text

from app.db.database import Base, engine
from app.db import models  # noqa: F401


def create_tables():
    """Create pgvector extension and SQLAlchemy tables for local setup.

    For production changes, use reviewed migrations rather than relying only
    on create_all. Neon usually has pgvector available; this enables it when
    the database role has permission.
    """
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    print("Database extension and tables are ready.")


if __name__ == "__main__":
    create_tables()
