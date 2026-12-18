"""Create every table, install the business-rule triggers and seed reference data."""

from app import models  # noqa: F401  (loads every model so Base.metadata knows all tables)
from app.db.bootstrap import install_triggers, seed_reference_data
from app.db.database import Base, engine

Base.metadata.create_all(bind=engine)

with engine.begin() as connection:
    install_triggers(connection)
    seed_reference_data(connection)

print("Tables, triggers and reference data are ready!")
