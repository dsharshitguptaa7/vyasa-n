"""
Atharva Veda (NIVARAN-AI) Dependencies
Guarantees strict separation between Applicant, Admin, and Institutional Authority personas.
"""
import re
from typing import Optional, Set
from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.core.config import settings
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole

# Canonical authority specifications for Dean Executive Authority
CANONICAL_DEAN_DESIGNATION = "Dean"
CANONICAL_DEAN_RD_DESIGNATION = "Dean"  # Deprecated alias pointing to canonical Dean designation


def resolve_institutional_domain() -> str:
    """
    Dynamically resolves the institutional email domain from configuration.
    """
    if hasattr(settings, "SUPPORT_CONTACT_EMAIL") and "@" in settings.SUPPORT_CONTACT_EMAIL:
        return settings.SUPPORT_CONTACT_EMAIL.split("@")[-1].strip().lower()
    if hasattr(settings, "EMAIL_FROM_ADDRESS") and "@" in settings.EMAIL_FROM_ADDRESS:
        return settings.EMAIL_FROM_ADDRESS.split("@")[-1].strip().lower()
    return "csjmu.ac.in"


def is_institutional_domain(email_str: Optional[str], inst_domain: Optional[str] = None) -> bool:
    """
    Validates whether an email string belongs to the authorized institutional domain hierarchy.
    """
    if not email_str or "@" not in email_str:
        return False
    domain = email_str.split("@")[-1].strip().lower()
    target = (inst_domain or resolve_institutional_domain()).lower()
    return (
        domain == target
        or domain.endswith("." + target)
        or domain == "csjmu.ac.in"
        or domain.endswith(".csjmu.ac.in")
    )


def resolve_authority_institutional_jurisdiction(authority: NivaranAuthority, user: User) -> dict:
    """
    Resolves the institutional scope and jurisdiction from the active authority assignment.
    """
    inst_domain = resolve_institutional_domain()
    user_email = (getattr(user, "email", "") or "").strip().lower()
    auth_email = (getattr(authority, "email_snapshot", "") or "").strip().lower()

    return {
        "authority_id": getattr(authority, "id", None),
        "user_id": getattr(user, "id", None),
        "role": authority.role.value if hasattr(authority.role, "value") else str(authority.role),
        "institution": "Chhatrapati Shahu Ji Maharaj University (CSJMU)",
        "institutional_domain": inst_domain,
        "user_email": user_email,
        "authority_email": auth_email,
        "department": getattr(authority, "department", None) or "Office of the Dean",
        "designation": getattr(authority, "designation", None) or CANONICAL_DEAN_DESIGNATION,
        "is_active": getattr(authority, "is_active", True),
    }


def is_authorized_dean(authority: Optional[NivaranAuthority], user: User) -> bool:
    """
    Validates institutional jurisdiction and authority mapping for the canonical Dean authority:
    1. Caller must have an active NivaranAuthority profile with canonical role == DEAN.
    2. Active authority assignment must be linked to the authenticated user.
    3. Institutional jurisdiction is derived dynamically from the active authority assignment,
       without requiring restrictive email domain matching or fragile designation strings.
    """
    if not authority or authority.role != NivaranRole.DEAN or not getattr(authority, "is_active", True):
        return False

    if not user:
        return False

    if hasattr(authority, "vyasa_user_id") and hasattr(user, "id"):
        if authority.vyasa_user_id and user.id and authority.vyasa_user_id != user.id:
            return False

    return True


# Backward compatibility alias
is_authorized_dean_of_rd = is_authorized_dean


def get_current_atharva_user(current_user: User = Depends(get_current_user)) -> User:
    """
    Validates that the current user has an active platform session.
    """
    return current_user


def get_current_nivaran_authority(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Optional[NivaranAuthority]:
    """
    Resolves active institutional authority record for the authenticated caller, if appointed.
    """
    return db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )


def require_atharva_applicant(current_user: User = Depends(get_current_user)) -> User:
    """
    Validates that the caller is an active, non-deleted user with the 'applicant' platform role.
    Institutional authorities and platform administrators without applicant role are denied.
    """
    if getattr(current_user, "is_deleted", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your user account has been deleted.",
        )

    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your user account is suspended or deactivated.",
        )

    roles = [r.name.lower() for r in current_user.roles]
    if "applicant" not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to registered applicants only.",
        )
    return current_user


def require_atharva_manager(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Validates that the caller is an appointed Institutional Authority with the MANAGER role.
    Administrators, applicants, and other authority roles are denied business triage access.
    """
    authority = db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )
    if not authority or authority.role != NivaranRole.MANAGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Atharva Veda Managers.",
        )
    return current_user


def require_atharva_assistant_dean(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Validates that the caller is an appointed Institutional Authority with the ASSISTANT_DEAN role.
    """
    authority = db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )
    if not authority or authority.role != NivaranRole.ASSISTANT_DEAN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Atharva Veda Assistant Deans.",
        )
    return current_user


def require_atharva_associate_dean(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Validates that the caller is an appointed Institutional Authority with the ASSOCIATE_DEAN role.
    """
    authority = db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )
    if not authority or authority.role != NivaranRole.ASSOCIATE_DEAN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Atharva Veda Associate Deans.",
        )
    return current_user


def require_atharva_dean(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Centralized dynamic authorization dependency for Dean Executive Command Center.
    Single source of truth is the active NivaranAuthority assignment in Authority Management.

    Execution Flow:
    1. Authenticate current user via get_current_user.
    2. Resolve their active DEAN authority assignment from authority management records.
    3. Verify that the assignment exists and is active.
    4. Verify that the assigned authority type is DEAN.
    5. Resolve the institution and jurisdiction from the authorized assignment.
    6. Attach institutional jurisdiction scope to current_user and grant access.
    """
    authority = db.scalar(
        select(NivaranAuthority)
        .where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.role == NivaranRole.DEAN,
            NivaranAuthority.is_active.is_(True),
        )
        .order_by(NivaranAuthority.updated_at.desc() if hasattr(NivaranAuthority, "updated_at") else NivaranAuthority.id.desc())
    )

    if not authority:
        # Check if user has an inactive or non-DEAN assignment for precise rejection feedback
        fallback_auth = db.scalar(
            select(NivaranAuthority).where(
                NivaranAuthority.vyasa_user_id == current_user.id
            )
        )
        if fallback_auth:
            authority = fallback_auth

    if not authority:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Atharva Veda Dean.",
        )

    if not authority.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Atharva Veda Dean.",
        )

    if authority.role != NivaranRole.DEAN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Atharva Veda Dean.",
        )

    if not is_authorized_dean(authority, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional Jurisdiction Restricted: Authorized Dean Required.",
        )

    # Attach dynamic active authority assignment and resolved institutional jurisdiction scope
    current_user.active_authority = authority
    current_user.institutional_scope = resolve_authority_institutional_jurisdiction(authority, current_user)

    return current_user


def require_atharva_dean_or_vc(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Executive oversight authorization dependency allowing BOTH:
    - Canonical DEAN (`require_atharva_dean` via active NivaranAuthority)
    - Supreme Executive Authority VICE_CHANCELLOR (`vice_chancellor` system role)

    Strictly preserves Dean-only grievance routing & case-transfer exclusivity while
    granting Vice Chancellor read/analytics/reporting access to Executive Command Center
    and Executive Reports without assigning any Dean role or NivaranAuthority record.
    """
    if getattr(current_user, "is_deleted", False) or not getattr(current_user, "is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or deleted.",
        )

    roles = {r.name.lower() for r in (getattr(current_user, "roles", None) or [])}
    if "vice_chancellor" in roles:
        current_user.active_authority = None
        current_user.institutional_scope = {
            "institution": "CSJMU",
            "scope_type": "ECOSYSTEM_UNIVERSITY",
            "role": "VICE_CHANCELLOR",
            "authority_id": None,
            "department": "Office of the Vice Chancellor",
            "designation": "Vice Chancellor",
            "is_active": True,
        }
        return current_user

    return require_atharva_dean(current_user=current_user, db=db)


def require_can_form_committee(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Enforces that only Associate Deans and Deans can form committees directly.
    Assistant Deans receive a clear 403 Forbidden explaining they can only request formation.
    """
    authority = db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )
    if not authority:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional authority profile required.",
        )
    if authority.role == NivaranRole.ASSISTANT_DEAN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Assistant Deans cannot directly form committees; please submit a Committee Formation Request.",
        )
    if authority.role not in (NivaranRole.ASSOCIATE_DEAN, NivaranRole.DEAN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Associate Deans and Deans are authorized to form committees.",
        )
    return current_user


def require_can_review_committee_request(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Enforces that only Associate Deans and Deans can review committee requests.
    """
    authority = db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )
    if not authority:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional authority profile required.",
        )
    if authority.role == NivaranRole.ASSISTANT_DEAN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Assistant Deans are not authorized to review committee formation requests.",
        )
    if authority.role not in (NivaranRole.ASSOCIATE_DEAN, NivaranRole.DEAN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Associate Deans and Deans are authorized to review committee formation requests.",
        )
    return current_user


def require_atharva_authority(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Validates that the caller is an appointed active Nivaran authority.
    """
    authority = db.scalar(
        select(NivaranAuthority).where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
    )
    if not authority:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional authority profile required.",
        )
    return current_user


def require_atharva_authority_or_vc(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Executive read-only oversight dependency allowing:
    - Any active Nivaran authority (`require_atharva_authority`)
    - Supreme Executive Authority VICE_CHANCELLOR (`vice_chancellor` system role)

    Strictly reserved for read-only committee directory/oversight endpoints.
    Mutation, formation, approval, voting, and chat actions continue to require
    `require_atharva_authority`, `require_can_form_committee`, or
    `require_can_review_committee_request`.
    """
    if getattr(current_user, "is_deleted", False) or not getattr(current_user, "is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive or deleted.",
        )

    roles = {r.name.lower() for r in (getattr(current_user, "roles", None) or [])}
    if "vice_chancellor" in roles:
        current_user.active_authority = None
        current_user.institutional_scope = {
            "institution": "CSJMU",
            "scope_type": "ECOSYSTEM_UNIVERSITY",
            "role": "VICE_CHANCELLOR",
            "authority_id": None,
            "department": "Office of the Vice Chancellor",
            "designation": "Vice Chancellor",
            "is_active": True,
        }
        return current_user

    return require_atharva_authority(current_user=current_user, db=db)
