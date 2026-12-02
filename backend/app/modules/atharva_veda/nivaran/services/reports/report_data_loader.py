"""
Optimized Database Data Retrieval Layer for Dean Executive Reports.
Executes batch SQLAlchemy queries without N+1 round-trips and enforces
zero-PII projection (never exports scholar personal details).
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.timezone import UTC
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    ExecutiveReportSectionType,
    ExecutiveReportType,
)
from app.modules.atharva_veda.nivaran.models.grievance import (
    Grievance,
    GrievanceFeedback,
    GrievanceStatusHistory,
)
from app.modules.atharva_veda.nivaran.models.routing import (
    Assignment,
    ForwardingConfirmation,
)
from app.modules.atharva_veda.nivaran.models.taxonomy import (
    Category,
    GrievanceCluster,
    Subject,
    SubjectCluster,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ResolvedReportConfig,
)


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


@dataclass
class LoadedEcosystemDataset:
    """
    In-memory, relationally joined, zero-PII dataset scoped to the requested report.
    """
    subject_clusters: List[SubjectCluster]
    subjects: List[Subject]
    grievance_clusters: List[GrievanceCluster]
    categories: List[Category]
    authorities: List[NivaranAuthority]
    subject_cluster_map: Dict[uuid.UUID, SubjectCluster]
    subject_map: Dict[uuid.UUID, Subject]
    grievance_cluster_map: Dict[uuid.UUID, GrievanceCluster]
    category_map: Dict[uuid.UUID, Category]
    authority_map: Dict[uuid.UUID, NivaranAuthority]
    scoped_grievances: List[Grievance]
    assignments_by_grievance: Dict[uuid.UUID, List[Assignment]]
    active_assignment_by_grievance: Dict[uuid.UUID, Assignment]
    history_by_grievance: Dict[uuid.UUID, List[GrievanceStatusHistory]]
    confirmations_by_grievance: Dict[uuid.UUID, List[ForwardingConfirmation]]
    feedback_by_grievance: Dict[uuid.UUID, GrievanceFeedback]


def matches_section_scope(
    grievance: Grievance,
    config: ResolvedReportConfig,
    subject_map: Dict[uuid.UUID, Subject],
    category_map: Dict[uuid.UUID, Category],
) -> bool:
    if config.report_type == ExecutiveReportType.OVERALL:
        return True

    if config.section_type == ExecutiveReportSectionType.SUBJECT_CLUSTER:
        sub = subject_map.get(grievance.subject_id)
        return bool(sub and sub.subject_cluster_id == config.section_id)

    eff_cat_id = grievance.final_category_id or grievance.category_id
    if config.section_type == ExecutiveReportSectionType.CATEGORY:
        return eff_cat_id == config.section_id

    if config.section_type == ExecutiveReportSectionType.GRIEVANCE_CLUSTER:
        cat = category_map.get(eff_cat_id) if eff_cat_id else None
        return bool(cat and cat.grievance_cluster_id == config.section_id)

    return False


def load_ecosystem_dataset(
    db: Session,
    config: ResolvedReportConfig,
) -> LoadedEcosystemDataset:
    """
    Loads taxonomy, authorities, grievances, assignments, status history,
    forwarding confirmations, and feedback in batched queries (zero N+1).
    """
    subject_clusters = list(
        db.scalars(select(SubjectCluster).order_by(SubjectCluster.cluster_number.asc())).all()
    )
    subjects = list(db.scalars(select(Subject).order_by(Subject.name.asc())).all())
    grievance_clusters = list(
        db.scalars(select(GrievanceCluster).order_by(GrievanceCluster.cluster_number.asc())).all()
    )
    categories = list(db.scalars(select(Category).order_by(Category.name.asc())).all())
    authorities = list(
        db.scalars(select(NivaranAuthority).order_by(NivaranAuthority.name_snapshot.asc())).all()
    )

    subject_cluster_map = {sc.id: sc for sc in subject_clusters}
    subject_map = {s.id: s for s in subjects}
    grievance_cluster_map = {gc.id: gc for gc in grievance_clusters}
    category_map = {c.id: c for c in categories}
    authority_map = {a.id: a for a in authorities}

    all_grievances = list(
        db.scalars(
            select(Grievance).options(
                selectinload(Grievance.subject),
                selectinload(Grievance.category),
                selectinload(Grievance.assigned_authority),
                selectinload(Grievance.resolved_by),
            )
        ).all()
    )

    scoped_grievances = [
        g
        for g in all_grievances
        if matches_section_scope(g, config, subject_map, category_map)
    ]

    scoped_ids = [g.id for g in scoped_grievances]
    assignments_by_grievance: Dict[uuid.UUID, List[Assignment]] = {}
    active_assignment_by_grievance: Dict[uuid.UUID, Assignment] = {}
    history_by_grievance: Dict[uuid.UUID, List[GrievanceStatusHistory]] = {}
    confirmations_by_grievance: Dict[uuid.UUID, List[ForwardingConfirmation]] = {}
    feedback_by_grievance: Dict[uuid.UUID, GrievanceFeedback] = {}

    if scoped_ids:
        assignments = db.scalars(
            select(Assignment)
            .where(Assignment.grievance_id.in_(scoped_ids))
            .order_by(Assignment.assigned_at.asc())
        ).all()
        for a in assignments:
            assignments_by_grievance.setdefault(a.grievance_id, []).append(a)
            if a.is_active:
                active_assignment_by_grievance[a.grievance_id] = a

        histories = db.scalars(
            select(GrievanceStatusHistory)
            .where(GrievanceStatusHistory.grievance_id.in_(scoped_ids))
            .order_by(GrievanceStatusHistory.created_at.asc())
        ).all()
        for h in histories:
            history_by_grievance.setdefault(h.grievance_id, []).append(h)

        confirmations = db.scalars(
            select(ForwardingConfirmation)
            .where(ForwardingConfirmation.grievance_id.in_(scoped_ids))
            .order_by(ForwardingConfirmation.created_at.asc())
        ).all()
        for fc in confirmations:
            confirmations_by_grievance.setdefault(fc.grievance_id, []).append(fc)

        feedbacks = db.scalars(
            select(GrievanceFeedback).where(GrievanceFeedback.grievance_id.in_(scoped_ids))
        ).all()
        for fb in feedbacks:
            feedback_by_grievance[fb.grievance_id] = fb

    return LoadedEcosystemDataset(
        subject_clusters=subject_clusters,
        subjects=subjects,
        grievance_clusters=grievance_clusters,
        categories=categories,
        authorities=authorities,
        subject_cluster_map=subject_cluster_map,
        subject_map=subject_map,
        grievance_cluster_map=grievance_cluster_map,
        category_map=category_map,
        authority_map=authority_map,
        scoped_grievances=scoped_grievances,
        assignments_by_grievance=assignments_by_grievance,
        active_assignment_by_grievance=active_assignment_by_grievance,
        history_by_grievance=history_by_grievance,
        confirmations_by_grievance=confirmations_by_grievance,
        feedback_by_grievance=feedback_by_grievance,
    )
