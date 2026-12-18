# Employee Management System API

## Project links

- **GitHub repository:** https://github.com/didaceufitimana23-cmyk/Employee-Management-Sysytem-API
- **Hosted system:** https://employee-management-sysytem-api.onrender.com/
- **Swagger documentation:** https://employee-management-sysytem-api.onrender.com/docs
- **Login and CRUD page:** https://employee-management-sysytem-api.onrender.com/login
- **Health check:** https://employee-management-sysytem-api.onrender.com/health

## 1. Project overview

The Employee Management System API is a REST API built with Python and FastAPI. It provides a backend for managing employees and company operations.

The system currently supports:

- JWT and cookie-based authentication
- Company administrator access
- User account management
- Company and role management
- Department CRUD operations
- Employee CRUD operations
- Attendance check-in, check-out, and CRUD operations
- Leave request submission, review, cancellation, and deletion
- Payroll creation, listing, update, and deletion
- Platform, company, and employee dashboards
- Swagger/OpenAPI testing
- Hosted deployment on Render
- Hosted PostgreSQL database on Aiven

The hosted API is available at:

```text
https://employee-management-sysytem-api.onrender.com
```

## 2. Technology stack

| Component | Technology |
| --- | --- |
| API framework | FastAPI |
| Language | Python 3.12+ |
| Database ORM | SQLAlchemy |
| Database | PostgreSQL on Aiven |
| Authentication | JWT Bearer tokens and HTTP-only cookies |
| Password hashing | bcrypt |
| API specification | OpenAPI/Swagger |
| Hosting | Render |
| Containerization | Docker |
| Source control | GitHub |

## 3. Project structure

```text
app/
  main.py                 FastAPI application and routes
  core/                   Configuration, security, exceptions
  db/                     Database connection and bootstrap
  dependencies/           Authentication and role dependencies
  models/                 SQLAlchemy models and Pydantic schemas
  routers/                API endpoints
  services/               Business logic
  static/                 Login and CRUD browser interface
  utils/                  Shared helpers
migrations/               Alembic database migrations
scripts/                  Database, seed, and utility scripts
tests/                    Automated tests
Dockerfile                Render container configuration
render.yaml               Render Blueprint configuration
mysql_employee_management.sql
                          MySQL/XAMPP schema and demo data
pyproject.toml            Python dependencies
```

## 4. Authentication

The API supports two authentication methods:

1. **Bearer token**
2. **HTTP-only cookie**

The login endpoint returns:

```json
{
  "message": "Logged in successfully",
  "access_token": "<jwt-token>",
  "token_type": "bearer"
}
```

### Bearer authentication

Send the token in the request header:

```http
Authorization: Bearer <access_token>
```

### Cookie authentication

The login endpoint sets an HTTP-only cookie named:

```text
access_token
```

The browser retains this cookie for authenticated requests.

## 5. Demo administrator account

Use this account to test the hosted API:

| Field | Value |
| --- | --- |
| Email | `admin23@gmail.com` |
| Password | `Admin123!` |
| Role | `ADMIN` |

This account is for demonstration and testing.

## Current project records

The hosted database contains the following records:

| Record | Details |
| --- | --- |
| Company | `RP KIGALI COLLEGE` |
| Company ID | `2` |
| Registration number | `RP-KIGALI-COLLEGE-001` |
| Company status | `PENDING` |
| Company email | `info@rpkigalicollege.example.com` |
| Employee | `Gashema` |
| Employee ID | `3` |
| Department | `ICT` (department ID `7`) |
| Employee number | `EMP-GASHEMA-ICT-001` |
| Employee email | `gashema@example.com` |
| Employee position | `ICT Employee` |
| Employee status | `ACTIVE` |

## 6. Swagger testing guide

Open:

```text
https://employee-management-sysytem-api.onrender.com/docs
```

### Login and authorize

1. Run `POST /api/auth/login`.
2. Enter:

   ```json
   {
     "email": "admin23@gmail.com",
     "password": "Admin123!"
   }
   ```

3. Copy the `access_token` from the response.
4. Click **Authorize** in Swagger.
5. Select **BearerAuth**.
6. Paste the token without the `Bearer` prefix.
7. Click **Authorize**.

Swagger will now send the token to protected endpoints.

## 7. Department CRUD test

The demo administrator can test the complete department CRUD flow.

### GET departments

```http
GET /api/departments?limit=100&offset=0
```

Returns a paginated department list:

```json
{
  "items": [],
  "total": 0
}
```

### POST department

```http
POST /api/departments
```

Example body:

```json
{
  "company_id": 1,
  "department_name": "Operations",
  "description": "Operations department"
}
```

The API creates the department and returns its generated ID.

### PATCH department

```http
PATCH /api/departments/{department_id}
```

Example body:

```json
{
  "department_name": "Operations Updated",
  "description": "Updated operations department"
}
```

### DELETE department

```http
DELETE /api/departments/{department_id}
```

Returns:

```json
{
  "message": "Department deleted"
}
```

## 8. Main API endpoints

### Authentication

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/auth/register` | Register an employee account |
| POST | `/api/auth/login` | Login and receive a token |
| GET | `/api/auth/me` | Get the current user profile |
| POST | `/api/auth/logout` | Logout and clear the cookie |
| POST | `/api/auth/change-password` | Change the current password |
| POST | `/api/auth/pin` | Set or update a transaction PIN |
| POST | `/api/auth/pin/verify` | Verify a transaction PIN |

### Users and roles

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/users` | List users |
| POST | `/api/users` | Create a user |
| GET | `/api/users/{user_id}` | Get a user |
| PATCH | `/api/users/{user_id}` | Update a user |
| PATCH | `/api/users/{user_id}/status` | Change user status |
| GET | `/api/roles` | List roles |

### Companies

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/companies` | Register a company |
| GET | `/api/companies` | List companies |
| GET | `/api/companies/{company_id}` | Get a company |
| PATCH | `/api/companies/{company_id}` | Update a company |
| PATCH | `/api/companies/{company_id}/review` | Approve or reject a company |
| PATCH | `/api/companies/{company_id}/status` | Change company status |

### Departments and employees

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/departments` | List departments |
| POST | `/api/departments` | Create a department |
| PATCH | `/api/departments/{department_id}` | Update a department |
| DELETE | `/api/departments/{department_id}` | Delete a department |
| GET | `/api/employees` | List employees |
| POST | `/api/employees` | Create an employee |
| GET | `/api/employees/{employee_id}` | Get an employee |
| PATCH | `/api/employees/{employee_id}` | Update an employee |
| DELETE | `/api/employees/{employee_id}` | Delete an employee |

### Attendance

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/attendance` | List attendance |
| POST | `/api/attendance` | Create attendance |
| GET | `/api/attendance/{attendance_id}` | Get attendance |
| PATCH | `/api/attendance/{attendance_id}` | Update attendance |
| DELETE | `/api/attendance/{attendance_id}` | Delete attendance |
| POST | `/api/attendance/check-in` | Check in |
| POST | `/api/attendance/check-out` | Check out |

### Leave requests

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/leave-requests` | List leave requests |
| POST | `/api/leave-requests` | Submit a leave request |
| GET | `/api/leave-requests/{leave_id}` | Get a leave request |
| PATCH | `/api/leave-requests/{leave_id}/review` | Review a leave request |
| PATCH | `/api/leave-requests/{leave_id}/cancel` | Cancel a leave request |
| DELETE | `/api/leave-requests/{leave_id}` | Delete a leave request |

### Payroll

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/payroll` | List payroll records |
| POST | `/api/payroll` | Create payroll |
| GET | `/api/payroll/{payroll_id}` | Get payroll |
| PATCH | `/api/payroll/{payroll_id}` | Update payroll |
| DELETE | `/api/payroll/{payroll_id}` | Delete payroll |

### Dashboard

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/dashboard/{scope}` | Get dashboard data for the requested scope |

## 9. Health check

```http
GET /health
```

Expected response:

```json
{
  "message": "Api is up and running!"
}
```

## 10. Hosted deployment

The hosted service is deployed on Render using Docker.

### Hosting components

| Component | Provider |
| --- | --- |
| API hosting | Render |
| Database | Aiven PostgreSQL |
| Source repository | GitHub |
| Container build | Docker |

### Production environment variables

The following variables are configured in Render:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Hosted PostgreSQL connection URL |
| `SECRET_KEY` | JWT signing secret |
| `ALGORITHM` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime |
| `COOKIE_SECURE` | Use secure HTTPS cookies |
| `SMTP_HOST` | SMTP server |
| `SMTP_PORT` | SMTP port |
| `SMTP_TLS` | Enable TLS |
| `SMTP_USER` | SMTP username |
| `SMTP_PASSWORD` | SMTP password |
| `FROM_EMAIL` | Sender email |
| `FROM_NAME` | Sender name |

Production secrets must be stored in Render's environment settings and must not be committed to GitHub.

## 11. Local setup

### Requirements

- Python 3.12 or newer
- PostgreSQL or MySQL/MariaDB
- Git
- Docker, optional

### Install dependencies

```powershell
py -3.14 -m pip install .
```

### Configure `.env`

For hosted PostgreSQL:

```env
DATABASE_URL="postgresql://USER:PASSWORD@HOST:PORT/DATABASE?sslmode=require"
SECRET_KEY="<generate-a-long-random-secret>"
ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=30
COOKIE_SECURE=true

SMTP_HOST="smtp.gmail.com"
SMTP_PORT=587
SMTP_TLS=true
SMTP_USER=""
SMTP_PASSWORD=""
FROM_EMAIL="noreply@example.com"
FROM_NAME="Employee Management System"
```

For local XAMPP/MySQL:

```env
DATABASE_URL="mysql+pymysql://root:@localhost:3307/employee_management_system"
```

### Run locally

```powershell
py -3.14 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## 12. Database migrations

Create or update the hosted database schema:

```powershell
py -3.14 -m alembic upgrade head
```

The migration chain creates the schema, seed roles, and employee-management tables.

## 13. Testing

Run the test suite:

```powershell
py -3.14 -m pytest tests -q
```

Run lint checks:

```powershell
py -3.14 -m ruff check app migrations scripts tests
```

## 14. Render free-instance behavior

The free Render service spins down after inactivity. The first request after inactivity can take up to 50 seconds while the service starts.

If the API is temporarily slow:

1. Wait for the instance to wake.
2. Retry the request.
3. Check `/health`.

## 15. Troubleshooting

### Login returns 401

- Confirm the email and password.
- Confirm the account status is `ACTIVE`.
- Confirm the database contains the demo account.

### Protected endpoint returns 401

- Confirm that the token was copied completely.
- Confirm `BearerAuth` is selected in Swagger.
- Confirm the token was pasted without the `Bearer` prefix.

### Database connection fails

- Confirm `DATABASE_URL` is correct.
- Confirm the database provider allows Render connections.
- Confirm SSL settings are correct.
- Confirm the database schema exists.

### Render deployment fails

- Confirm `Dockerfile` exists in the repository root.
- Confirm the GitHub repository is public or connected to Render.
- Confirm all required environment variables are set.
- Review the Render build and deploy logs.

## 16. Security notes

- Never commit `.env` files or database passwords.
- Use a long random `SECRET_KEY`.
- Keep `COOKIE_SECURE=true` on HTTPS deployments.
- Use separate development and production database credentials.
- Rotate credentials if they have been exposed.
- Restrict database access to required IP addresses when possible.

## 17. Project maintenance

To update the hosted API:

1. Change the project locally.
2. Run tests and compile checks.
3. Commit the changes.
4. Push to the `main` branch.
5. Render automatically rebuilds and deploys the service.

Example:

```powershell
git add .
git commit -m "Describe the change"
git push origin main
```

## 18. Contact and repository

For source code, deployment files, migrations, tests, and the latest project updates, use:

```text
https://github.com/didaceufitimana23-cmyk/Employee-Management-Sysytem-API
```
