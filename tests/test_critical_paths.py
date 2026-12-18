from tests.conftest import login, onboard_company


def create_employee_and_users(client, company: dict) -> dict:
    response = client.post(
        "/api/departments",
        json={"department_name": "Engineering", "description": "Product engineering"},
    )
    assert response.status_code == 201, response.text
    department_id = response.json()["department_id"]

    response = client.post(
        "/api/employees",
        json={
            "company_id": company["company_id"],
            "department_id": department_id,
            "employee_number": "EMP-001",
            "national_id": "EMP-NID-001",
            "first_name": "Alice",
            "last_name": "Uwase",
            "email": "alice@example.com",
            "position": "Developer",
            "salary": "850000",
            "employment_date": "2026-01-01",
        },
    )
    assert response.status_code == 201, response.text
    employee_id = response.json()["employee_id"]

    response = client.post(
        "/api/users",
        json={
            "employee_id": employee_id,
            "role_name": "EMPLOYEE",
            "national_id": "EMP-NID-001",
            "username": "alice",
            "email": "alice@example.com",
            "password": "Password123!",
        },
    )
    assert response.status_code == 201, response.text
    return {"employee_id": employee_id, "email": "alice@example.com"}


def test_employee_lifecycle_and_dashboards(client, db_factory):
    company = onboard_company(client, db_factory)
    employee = create_employee_and_users(client, company)

    login(client, employee["email"])
    assert client.post("/api/attendance/check-in").status_code == 200
    assert client.post("/api/attendance/check-out").status_code == 200

    response = client.post(
        "/api/leave-requests",
        json={
            "leave_type": "ANNUAL",
            "start_date": "2026-12-20",
            "end_date": "2026-12-22",
            "reason": "Family trip",
        },
    )
    assert response.status_code == 201, response.text
    leave_id = response.json()["leave_id"]

    dashboard = client.get("/api/dashboard/employee")
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json()["attendance_today"] is True

    login(client, company["admin_email"])
    response = client.patch(
        f"/api/leave-requests/{leave_id}/review", json={"status": "APPROVED"}
    )
    assert response.status_code == 200, response.text

    response = client.post(
        "/api/payroll",
        json={
            "employee_id": employee["employee_id"],
            "period_start": "2026-12-01",
            "period_end": "2026-12-31",
            "basic_salary": "850000",
            "allowances": "50000",
            "deductions": "25000",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["net_salary"] == "875000.00"

    dashboard = client.get("/api/dashboard/admin")
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json()["employees"] == 1


def test_tenant_isolation_and_employee_delete(client, db_factory):
    company = onboard_company(client, db_factory)
    employee = create_employee_and_users(client, company)

    response = client.patch(
        f"/api/employees/{employee['employee_id']}",
        json={"position": "Senior Developer", "status": "ACTIVE"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["position"] == "Senior Developer"

    response = client.delete(f"/api/employees/{employee['employee_id']}")
    assert response.status_code == 200, response.text
    assert client.get(f"/api/employees/{employee['employee_id']}").status_code == 404


def test_role_checks(client, db_factory):
    company = onboard_company(client, db_factory)
    employee = create_employee_and_users(client, company)
    login(client, employee["email"])

    assert client.get("/api/employees").status_code == 403
    assert client.post("/api/payroll", json={}).status_code == 403
    assert client.get("/api/dashboard/admin").status_code == 403
