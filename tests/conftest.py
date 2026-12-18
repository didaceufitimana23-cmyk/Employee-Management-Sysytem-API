"""Shared pytest fixtures for the Employee Management System API."""

from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_password
from app.db.bootstrap import install_triggers, seed_reference_data
from app.db.database import Base, get_db
from app.main import app
from app.models.auth import Role, UserAccount
from app.models.base import UserStatus

TEST_DB_NAME = "employee_management_api_test"
ADMIN_DATABASE_URL = "postgresql://postgres:123@localhost:5432/postgres"
TEST_DATABASE_URL = f"postgresql://postgres:123@localhost:5432/{TEST_DB_NAME}"


def _ensure_test_database() -> None:
    with psycopg.connect(ADMIN_DATABASE_URL, autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB_NAME,)
        ).fetchone()
        if not exists:
            connection.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')


@pytest.fixture(scope="session")
def engine():
    _ensure_test_database()
    test_engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    with test_engine.begin() as connection:
        install_triggers(connection)
        seed_reference_data(connection)
    yield test_engine
    test_engine.dispose()


@pytest.fixture()
def db_factory(engine) -> sessionmaker:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client(engine, db_factory) -> Iterator[TestClient]:
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE TABLE attendance, leave_request, payroll, "
                "user_account, employee, department, company "
                "RESTART IDENTITY CASCADE"
            )
        )
        seed_reference_data(connection)

    def override_get_db():
        db = db_factory()
        try:
            with db.begin():
                yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login(client: TestClient, email: str, password: str = "Password123!") -> None:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text


def create_super_admin(db_factory: sessionmaker) -> None:
    db: Session = db_factory()
    try:
        role = db.query(Role).filter(Role.role_name == "SUPER_ADMIN").one()
        db.add(
            UserAccount(
                company_id=None,
                role_id=role.role_id,
                national_id="SUPER-1",
                username="superadmin",
                email="super@example.com",
                password_hash=hash_password("Password123!"),
                status=UserStatus.ACTIVE,
            )
        )
        db.commit()
    finally:
        db.close()


def onboard_company(client: TestClient, db_factory: sessionmaker) -> dict:
    create_super_admin(db_factory)
    login(client, "super@example.com")
    response = client.post(
        "/api/companies",
        json={
            "company_name": "Acme HR Ltd",
            "registration_number": "REG-HR-1",
            "registration_certificate": "certificate.pdf",
            "email": "company@example.com",
            "admin_username": "company_admin",
            "admin_email": "admin@example.com",
            "admin_national_id": "ADMIN-NID-1",
            "admin_password": "Password123!",
        },
    )
    assert response.status_code == 201, response.text
    company_id = response.json()["company_id"]

    response = client.patch(
        f"/api/companies/{company_id}/review", json={"status": "APPROVED"}
    )
    assert response.status_code == 200, response.text
    login(client, "admin@example.com")
    return {"company_id": company_id, "admin_email": "admin@example.com"}
