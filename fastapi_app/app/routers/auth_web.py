from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AppRoles, Role, User, UserType
from app.security import (
    SESSION_COOKIE_NAME,
    create_access_token,
    flash,
    get_optional_user,
    hash_password,
    verify_password,
)
from app.templating import render

router = APIRouter(prefix="/auth", tags=["Web Authentication"])


@router.get("/login")
def login_page(
    request: Request,
    next: str = "/",
    user: Optional[User] = Depends(get_optional_user),
):
    if user:
        return RedirectResponse(url=next or "/", status_code=303)
    return render(
        request,
        "auth/login.html",
        {
            "title": "Operator Sign In",
            "next_url": next or "/",
            "is_dev": settings.app_env.lower() == "development",
        },
    )


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    remember_me: bool = Form(default=False),
    next_url: str = Form(default="/"),
    db: Session = Depends(get_db),
):
    user = (
        db.query(User)
        .filter(func.lower(User.email) == email.strip().lower(), User.is_active.is_(True))
        .first()
    )
    if not user or not verify_password(password, user.password_hash):
        return render(
            request,
            "auth/login.html",
            {
                "title": "Operator Sign In",
                "next_url": next_url or "/",
                "error_message": "Invalid operator credentials. Verify your institutional email and password.",
                "prefill_email": email,
                "is_dev": settings.app_env.lower() == "development",
            },
            status_code=401,
        )

    expires_mins = 60 * 24 * 7 if remember_me else settings.access_token_expire_minutes
    token = create_access_token(user.id, user.email, expires_minutes=expires_mins)
    dest = next_url if next_url.startswith("/") else "/"
    response = RedirectResponse(url=dest, status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=expires_mins * 60,
        samesite="lax",
    )
    return response


@router.get("/register")
def register_page(
    request: Request,
    user: Optional[User] = Depends(get_optional_user),
):
    if user:
        return RedirectResponse(url="/", status_code=303)
    return render(request, "auth/register.html", {"title": "Operator Enrollment"})


@router.post("/register")
def register_submit(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_email = email.strip().lower()
    if password != confirm_password:
        return render(
            request,
            "auth/register.html",
            {
                "title": "Operator Enrollment",
                "error_message": "Password and confirmation password do not match.",
            },
            status_code=400,
        )
    if len(password) < 8:
        return render(
            request,
            "auth/register.html",
            {
                "title": "Operator Enrollment",
                "error_message": "Password must be at least 8 characters.",
            },
            status_code=400,
        )
    if db.query(User).filter(func.lower(User.email) == clean_email).first():
        return render(
            request,
            "auth/register.html",
            {
                "title": "Operator Enrollment",
                "error_message": "An operator profile with this email already exists.",
            },
            status_code=400,
        )

    default_role = db.query(Role).filter(Role.name == AppRoles.RELATIONSHIP_OFFICER).first()
    new_user = User(
        email=clean_email,
        password_hash=hash_password(password),
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        user_type=UserType.Staff,
        account_role_type=AppRoles.RELATIONSHIP_OFFICER,
        is_active=True,
        is_kyc_complete=False,
    )
    if default_role:
        new_user.roles.append(default_role)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(new_user.id, new_user.email)
    flash(request, f"Welcome to TCS Sovereign, {new_user.full_name}.", "success")
    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=settings.access_token_expire_minutes * 60,
        samesite="lax",
    )
    return response


@router.post("/logout")
def logout_submit():
    response = RedirectResponse(url="/auth/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response
