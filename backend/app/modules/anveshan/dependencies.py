"""
RBAC and ownership dependencies for ANVESHAN Supervisor Self-Service Portal.
"""
from dataclasses import dataclass
import uuid

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.modules.sama_veda.phd.models.registry import PhdSupervisor


@dataclass(frozen=True)
class SupervisorActorContext:
    """Resolved authenticated Supervisor identity derived strictly from PhdSupervisor.user_id."""

    user: User
    user_id: uuid.UUID
    supervisor: PhdSupervisor
    supervisor_id: uuid.UUID
    employee_code: str
    display_name: str


def get_phd_supervisor(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupervisorActorContext:
    """
    Validates an authenticated Supervisor session.
    - get_current_user enforces active, non-deleted, valid token_version, and cleared must_change_password.
    - Explicitly excludes super_admin and non-supervisor accounts.
    - Resolves PhdSupervisor strictly via PhdSupervisor.user_id == current_user.id (IDOR-proof).
    """
    role_names = {
        str(getattr(r, "name", "")).strip().lower()
        for r in (getattr(current_user, "roles", None) or [])
    }

    if "super_admin" in role_names:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin platform accounts are excluded from SHODHSETU Supervisor self-service.",
        )

    if "supervisor" not in role_names:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to authenticated SHODHSETU Supervisors.",
        )

    sup = db.scalar(
        select(PhdSupervisor).where(PhdSupervisor.user_id == current_user.id)
    )
    if sup is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No Supervisor profile is linked to this account. Contact the SHODHSETU Research Manager.",
        )

    return SupervisorActorContext(
        user=current_user,
        user_id=current_user.id,
        supervisor=sup,
        supervisor_id=sup.id,
        employee_code=(sup.employee_or_faculty_code or current_user.login_id or "").strip(),
        display_name=sup.full_name,
    )
