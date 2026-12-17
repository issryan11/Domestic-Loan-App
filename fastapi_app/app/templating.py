from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

from fastapi import Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AppRoles,
    ApprovalStatus,
    CreditFacilityRequest,
    CreditRequestStatus,
    ProfileApprovalRequest,
    TransactionApprovalRequest,
    User,
)
from app.security import pop_flashes

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def format_gmd(value: Any) -> str:
    try:
        dec = Decimal(str(value or 0))
    except Exception:
        dec = Decimal("0.00")
    sign = "-" if dec < 0 else ""
    return f"{sign}{settings.currency_code} {abs(dec):,.2f}"


def format_dt(value: Optional[datetime]) -> str:
    if not value:
        return "—"
    return value.strftime("%Y-%m-%d %H:%M")


def format_dshort(value: Optional[datetime]) -> str:
    if not value:
        return "—"
    return value.strftime("%d %b %Y")


templates.env.filters["gmd"] = format_gmd
templates.env.filters["dt"] = format_dt
templates.env.filters["dshort"] = format_dshort


def render(
    request: Request,
    template_name: str,
    context: Optional[dict[str, Any]] = None,
    db: Optional[Session] = None,
    current_user: Optional[User] = None,
    status_code: int = 200,
):
    nav_counts = {"tx_pending": 0, "profile_pending": 0, "facility_pending": 0}
    if db is not None:
        nav_counts["tx_pending"] = (
            db.query(TransactionApprovalRequest)
            .filter(TransactionApprovalRequest.status == ApprovalStatus.Pending)
            .count()
        )
        nav_counts["profile_pending"] = (
            db.query(ProfileApprovalRequest)
            .filter(ProfileApprovalRequest.status == ApprovalStatus.Pending)
            .count()
        )
        nav_counts["facility_pending"] = (
            db.query(CreditFacilityRequest)
            .filter(
                CreditFacilityRequest.status.in_(
                    [CreditRequestStatus.Submitted, CreditRequestStatus.PendingReview]
                )
            )
            .count()
        )

    merged: dict[str, Any] = {
        "request": request,
        "current_user": current_user,
        "flashes": pop_flashes(request),
        "settings": settings,
        "AppRoles": AppRoles,
        "nav_counts": nav_counts,
        "current_path": request.url.path,
        "now_year": datetime.utcnow().year,
    }
    if context:
        merged.update(context)
    return templates.TemplateResponse(request, template_name, merged, status_code=status_code)
