# Employee Management System API

FastAPI REST API for multi-company employee management. The API provides Swagger UI
for testing all employee, department, attendance, leave, payroll, account and
dashboard operations.

## Features

- Public organization onboarding and super-admin approval
- Company-scoped admin, HR and employee roles
- Employee directory with create, read, update and delete
- Department create, read, update and delete
- Daily attendance with employee check-in/check-out
- Leave request submission, review, cancellation and deletion
- Payroll creation, updates, processing and payment status
- Platform, company and employee dashboards
- Pagination, tenant isolation, validation and JSON errors

## Setup

Requirements: Python 3.12+, XAMPP/MySQL or MariaDB, and `uv`.

```powershell
uv sync
```

Create `.env`:

```env
DATABASE_URL="mysql+pymysql://root:@localhost:3307/employee_management_system"
SECRET_KEY="change-me"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Create the schema and demo data:

```powershell
Get-Content mysql_employee_management.sql -Raw |
  C:\xaaamp\mysql\bin\mysql.exe -uroot -P3307
```

## Run and test in Swagger

```powershell
.venv\Scripts\uvicorn.exe app.main:app --reload
```

Open:

- Login page: http://127.0.0.1:8000/login
- Documentation: http://127.0.0.1:8000/documentation
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/health

Authentication is cookie based. Use `POST /api/auth/login`, then run protected
operations in Swagger. The browser retains the login cookie.

The login response also returns an `access_token`. In Swagger, click **Authorize**,
choose **BearerAuth**, and paste the token value (without the `Bearer` prefix).
Protected endpoints accept either this Bearer token or the login cookie.

The login page uses the admin account:

- Email: `admin23@gmail.com`
- Password: `Admin123!`

It provides buttons for authenticated department `GET`, `POST`, `PATCH`, and
`DELETE` operations. The complete test creates a temporary department, updates
it, and deletes it.

## Render deployment

The repository includes `Dockerfile` and `render.yaml` for deployment to Render.
Render hosts the API, while MySQL/MariaDB must be hosted by a separate provider.

1. Push this project to GitHub.
2. In Render, create a **Blueprint** from the repository.
3. Set `DATABASE_URL` to your hosted MySQL URL, for example:
   `mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE`
4. Set the SMTP values required by the application.
5. Deploy the blueprint and open the generated `*.onrender.com` URL.

The database must contain the schema from `mysql_employee_management.sql`.
Import it to the hosted database before using the API.

## Project documentation

The complete project documentation is available in:

- [PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md)

## Current project records

- Company: `RP KIGALI COLLEGE` — ID `2`, status `PENDING`
- Employee: `Gashema` — ID `3`, department `ICT`, status `ACTIVE`

## Hosted links

- Hosted system: https://employee-management-sysytem-api.onrender.com/
- Swagger: https://employee-management-sysytem-api.onrender.com/docs
- Login and CRUD page: https://employee-management-sysytem-api.onrender.com/login
- GitHub: https://github.com/didaceufitimana23-cmyk/Employee-Management-Sysytem-API

## Main API groups

| Group | Operations |
| --- | --- |
| Auth | register, login, logout, profile, password |
| Companies | onboarding, review, status, update |
| Users | create, list, update, status |
| Departments | create, list, update, delete |
| Employees | create, list, read, update, delete |
| Attendance | create, list, read, update, delete, check-in, check-out |
| LeaveRequests | create, list, read, review, cancel, delete |
| Payroll | create, list, read, update, delete |
| Dashboard | platform, company admin and employee summaries |

## Suggested Swagger flow

1. `POST /api/auth/register` creates an employee account.
2. `POST /api/auth/login` logs in and sets the access cookie.
3. `POST /api/companies` registers a company (public).
4. Log in as a super admin and approve the company.
5. Log in as the company admin.
6. Create departments and employees.
7. Create HR/employee users and link them to employees.
8. Log in as an employee to check in/out and submit leave.
9. Log in as admin/HR to review leave and create payroll.
10. Call `GET /api/dashboard/admin` or `GET /api/dashboard/employee`.

## Roles

- `SUPER_ADMIN`: platform administration and company approval
- `ADMIN`: company setup and complete employee management
- `HR`: attendance, leave and payroll operations
- `EMPLOYEE`: own profile, attendance, leave and payroll view

## Validation

```powershell
.venv\Scripts\ruff.exe check app migrations scripts tests --no-cache
.venv\Scripts\python.exe -m pytest tests -q
```
