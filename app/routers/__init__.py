"""All API routers of the Money Landing API."""

from fastapi import APIRouter

from . import (
    attendance,
    auth,
    companies,
    dashboard,
    departments,
    employees,
    leave_requests,
    payroll,
    roles,
    users,
)

# Add each new router here and main.py picks it up automatically
all_routers: list[APIRouter] = [
    auth.router,
    users.router,
    roles.router,
    companies.router,
    departments.router,
    employees.router,
    attendance.router,
    leave_requests.router,
    payroll.router,
    dashboard.router,
]

__all__ = ["all_routers", "auth"]
