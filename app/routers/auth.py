"""Authentication endpoints: register, login, logout, me, password and PIN."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import validate_password_strength
from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.auth import TransactionPinRead, UserAccount, UserRead
from app.services import auth as auth_service
from app.services import pin_service
from app.utils.read import to_read

router = APIRouter(prefix="/api/auth", tags=["Auth"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]

COOKIE_NAME = "access_token"


class RegisterData(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    national_id: str = Field(max_length=50)
    password: str = Field(min_length=8, max_length=72)  # bcrypt limit is 72 bytes
    company_id: int | None = None


class LoginData(BaseModel):
    email: EmailStr = Field(examples=["admin23@gmail.com"])
    password: str = Field(examples=["Admin123!"])


class ChangePasswordData(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)  # bcrypt limit is 72 bytes


class PinSet(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$")  # plain; hash before saving


class PinVerify(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$")


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_account(data: RegisterData, db: DbSession):
    try:
        return auth_service.register_user(db, **data.model_dump())
    except auth_service.UserAlreadyExists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User Already Exist",
        )
    except auth_service.CompanyNotFound:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )
    except auth_service.RoleNotFound:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Roles are not set up. Run create_tables.py to seed them.",
        )


@router.post("/login")
def login(data: LoginData, response: Response, db: DbSession):
    try:
        user = auth_service.authenticate_user(db, data.email, data.password)
    except auth_service.InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Credential",
        )
    except auth_service.InactiveUser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )

    token = auth_service.create_user_token(user)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
    )
    return {
        "message": "Logged in successfully",
        "access_token": token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserRead)
def current_user(user: CurrentUser):
    """Return the profile of the currently logged in user."""
    return user


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(
        key=COOKIE_NAME,
        httponly=True,
        samesite="lax",
    )
    return {"message": "Logged out successfully"}


@router.post("/change-password")
def change_password(data: ChangePasswordData, user: CurrentUser, db: DbSession):
    """Change the password of the currently logged in user."""
    try:
        validate_password_strength(data.new_password)
        auth_service.change_password(
            db,
            user=user,
            current_password=data.current_password,
            new_password=data.new_password,
        )
    except auth_service.InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid current password",
        )
    return {"message": "Password changed successfully"}


@router.post("/pin", response_model=TransactionPinRead)
def set_pin(data: PinSet, user: CurrentUser, db: DbSession):
    """Set or update the transaction PIN of the current user."""
    pin_row = pin_service.set_pin(db, user, data.pin)
    return to_read(pin_row, TransactionPinRead)


@router.post("/pin/verify", response_model=TransactionPinRead)
def verify_pin(data: PinVerify, user: CurrentUser, db: DbSession):
    """Verify the transaction PIN of the current user."""
    pin_row = pin_service.verify_pin(db, user, data.pin)
    return to_read(pin_row, TransactionPinRead)
